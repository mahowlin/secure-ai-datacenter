"""L2 attachment and per-destination BGP producers."""

import ipaddress

from resolver import text


LABEL = "gitops.example.com/transport"
API_LABEL = "gitops.example.com/control-plane-ingress"
SERVICE_POOL_LABEL = "io.cilium/lb-pool"


def resource(api, kind, name, spec=None, *, namespace=None, annotations=None, labels=None):
    metadata = {"name": name}
    for key, value in (("namespace", namespace), ("annotations", annotations), ("labels", labels)):
        if value:
            metadata[key] = value
    doc = {"apiVersion": api, "kind": kind, "metadata": metadata}
    if spec is not None:
        doc["spec"] = spec
    return doc


def wave(number):
    return {"argocd.argoproj.io/sync-wave": str(number)}


def bond(config, addresses=()):
    interface = {
        "name": config["name"], "type": "bond", "state": "up",
        "link-aggregation": {"mode": "active-backup",
                             "options": {"miimon": "100", "primary": config["members"][0]},
                             "port": config["members"]},
        **addresses_on_interface(addresses),
    }
    return interface


def addresses_on_interface(addresses):
    families = {"ipv4": {"enabled": False}, "ipv6": {"enabled": False}}
    for value in addresses:
        address = ipaddress.ip_interface(value)
        family = {"enabled": True, "dhcp": False,
                  "address": [{"ip": str(address.ip), "prefix-length": address.network.prefixlen}]}
        if address.version == 6:
            family["autoconf"] = False
        families[f"ipv{address.version}"] = family
    return families


def nncp(name, selector, interfaces):
    return resource("nmstate.io/v1", "NodeNetworkConfigurationPolicy", name, {
        "nodeSelector": selector, "desiredState": {"interfaces": interfaces},
    }, annotations=wave(-2))


def underlay(site, tenant):
    uplink = site.tenant_bond["name"]

    def vlan(link, addresses=()):
        return {"name": f"{uplink}.{link.vlan}", "type": "vlan", "state": "up",
                "vlan": {"base-iface": uplink, "id": link.vlan}, **addresses_on_interface(addresses)}

    files = {}
    for idx, hostname in enumerate(site.nodes_names):
        interface = vlan(tenant.api, tenant.api.cidr(tenant.api_node_offset + idx))
        name = f"vlan-{tenant.api.vlan}-{tenant.name}-kube-api-peering-mgmt-{idx + 1}"
        files[f"nncp-{name}.yaml"] = nncp(name, {"kubernetes.io/hostname": hostname}, [interface])
    worker = vlan(tenant.worker)
    bridge = {"name": tenant.worker.bridge, "type": "linux-bridge", "state": "up",
              "bridge": {"port": [{"name": worker["name"]}]}, **addresses_on_interface(())}
    files["worker-bridge.yaml"] = nncp(f"vlan-{tenant.worker.vlan}-{tenant.attachment}",
                                       {LABEL: "enabled"}, [worker, bridge])
    return files


def bgp_cluster(name, selector, instances, sync_wave):
    return resource("isovalent.com/v1", "IsovalentBGPClusterConfig", name,
                    {"nodeSelector": selector, "bgpInstances": instances}, annotations=wave(sync_wave))


def bgp_side(site, tenant, management):
    """Emit the native peer and import-policy documents and their speaker instance."""
    if management:
        link = tenant.api
        instance = f"mgmt-{tenant.name}-kube-api-peering"
        advertise = f"control-plane-ingress-{tenant.name}-kube-api-peering"
        source_interface = f"{site.tenant_bond['name']}.{link.vlan}"
        import_prefixes = text(tenant.worker.networks)
        filenames = (f"{tenant.name}-bgp-peer-config", f"{tenant.name}-bgp-policy-import-policy")
        sync_wave = 1
    else:
        link = tenant.worker
        instance = f"{tenant.name}-{tenant.attachment}"
        advertise = instance
        source_interface = None
        import_prefixes = [f"{vip}/{vip.max_prefixlen}" for vip in tenant.api_vips]
        filenames = (f"bgp-peer-config-{tenant.attachment}-peer-config", f"bgp-policy-{tenant.attachment}-import-policy")
        sync_wave = 20

    documents = {}
    peers = []
    for ipv, addresses, prefix, suffix in zip((4, 6), link.peers, import_prefixes, ("", "-ipv6")):
        policy_name = f"{instance}-import-policy{suffix}"
        peer_name = f"{instance}-peer-config{suffix}"
        policy = {"import": {"statements": [{
            "actions": {"routeAction": "Accept"},
            "conditions": {f"prefixesV{ipv}": {"matchType": "Or", "matches": [{"prefix": prefix}]}},
        }]}}
        documents[f"{filenames[1]}{suffix}.yaml"] = resource(
            "isovalent.com/v1", "IsovalentBGPPolicy", policy_name, policy, annotations=wave(sync_wave))
        peer_config = {
            "families": [{"afi": f"ipv{ipv}", "safi": "unicast", "importPolicyRef": {"name": policy_name},
                          "advertisements": {"matchLabels": {"advertise": advertise}}}],
            "gracefulRestart": {"enabled": True, "restartTimeSeconds": 120},
            "timers": {"connectRetryTimeSeconds": 5, "holdTimeSeconds": 9, "keepAliveTimeSeconds": 3},
        }
        if management:
            peer_config.update({"bfdProfileRef": "aci-bfd-profile",
                                "transport": {"sourceInterface": source_interface}})
        documents[f"{filenames[0]}{suffix}.yaml"] = resource(
            "isovalent.com/v1", "IsovalentBGPPeerConfig", peer_name, peer_config, annotations=wave(sync_wave))
        peers.extend({
            "name": f"aci-vlan{link.vlan}{suffix}-peer-{idx}", "peerAddress": str(address),
            "peerASN": site.fabric["asn"], "peerConfigRef": {"name": peer_name},
        } for idx, address in enumerate(addresses, 1))
    return {"name": instance, "localASN": link.asn, "peers": peers}, documents


def bfd():
    return resource("isovalent.com/v1alpha1", "IsovalentBFDProfile", "aci-bfd-profile",
                    {"receiveIntervalMilliseconds": 999, "transmitIntervalMilliseconds": 999, "detectMultiplier": 5}, annotations=wave(1))


def advertisement(name, match, selector, asn, sync_wave):
    service = {"advertisementType": "Service", "selector": selector,
               "service": {"addresses": ["LoadBalancerIP"]}}
    if asn:
        service["attributes"] = {"communities": {"standard": [f"{asn}:100"]}}
    return resource("isovalent.com/v1", "IsovalentBGPAdvertisement", name, {"advertisements": [service]},
                    labels={"advertise": match}, annotations=wave(sync_wave))


def pool(name, selector, networks, sync_wave, labels=None):
    spec = {"blocks": [{"cidr": str(value)} for value in networks], "serviceSelector": selector}
    return resource("cilium.io/v2", "CiliumLoadBalancerIPPool", name, spec, labels=labels, annotations=wave(sync_wave))
