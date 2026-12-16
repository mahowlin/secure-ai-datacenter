#!/usr/bin/env python3
"""Check manual Argo wiring and L2Bridge semantics against the declared site."""

import argparse
from ipaddress import ip_address
import json
from pathlib import Path, PurePosixPath

import yaml

from gitops_renderer import ARGO_NAMESPACE, BOOTSTRAP, LOCAL, NETWORK, PARENT, WIRING
from gitops_renderer.network import API_LABEL, LABEL, SERVICE_POOL_LABEL
from resolver import cluster_network, management_site, read_yaml, resolve, text


ROOTS = {BOOTSTRAP, PARENT, "tenant-clusters", "sealed-secrets"}
FORBIDDEN = {"Job", "CronJob", "Secret", "SealedSecret", "Kustomization", "Application", "ApplicationSet"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def expected_apps(site):
    apps = {
        "platform-operators": f"{PARENT}/10-operators/install",
        "platform-operands": f"{PARENT}/10-operators/operands",
        "platform-image-mirrors": f"{PARENT}/20-openshift-platform/node-config",
        "cert-manager-example": f"{PARENT}/20-openshift-platform/cert-manager",
        "portworx-example": f"{PARENT}/30-platform-infrastructure/storage/portworx",
        "underlay-bond": f"{NETWORK}/underlay",
        "management-bgp": f"{NETWORK}/peering",
        "tetragon-example": f"{PARENT}/40-runtime-security/tetragon",
        "timescape-lite": f"{PARENT}/50-observability/timescape",
        "management-monitoring": f"{PARENT}/50-observability/monitoring",
        "sealed-secrets-example": "sealed-secrets",
    }
    out = {("management", name): path for name, path in apps.items()}
    for tenant in site.tenants:
        prefix = tenant.name
        out[("management", f"{prefix}-underlay")] = f"{NETWORK}/{prefix}"
        out[("management", f"{prefix}-dhcp")] = f"{NETWORK}/l2bridge/dhcp/{prefix}"
        for layer in ("prerequisites", "control-plane", "workers"):
            out[("management", f"{prefix}-{layer}")] = f"{PARENT}/60-hosted-clusters/{prefix}/{layer}"
        for layer in ("clife", "cilium", "bgp", "ingress"):
            out[(prefix, f"{prefix}-{layer}")] = f"tenant-clusters/{prefix}/30-platform-infrastructure/networking/{layer}"
        out[(prefix, f"{prefix}-smoke")] = f"tenant-clusters/{prefix}/70-user-apps/smoke"
    return out


def _check_app(site, doc, app, folder, scope, namespace):
    require(doc["apiVersion"] == "argoproj.io/v1alpha1" and doc["kind"] == "Application",
            f"{app}: expected an Argo CD Application")
    require(doc["metadata"]["name"] == app and doc["metadata"]["namespace"] == ARGO_NAMESPACE,
            f"{app}: wrong Application identity")
    spec = doc["spec"]
    require("automated" not in (spec.get("syncPolicy") or {}) and "sources" not in spec,
            f"{app}: use manual sync and a single source")
    require(spec["source"] == {
        "repoURL": site.defaults["repository"]["url"],
        "targetRevision": site.defaults["repository"]["revision"],
        "path": folder,
    }, f"{app}: must read its own plain manifest directory from the declared repository and revision")
    target = {"server": LOCAL} if scope == "management" else {"name": scope}
    require(spec["destination"] == {**target, "namespace": namespace}, f"{app}: wrong destination")


def _entries(value):
    if isinstance(value, dict):
        for key, child in value.items():
            yield key, child
            yield from _entries(child)
    elif isinstance(value, list):
        for child in value:
            yield from _entries(child)


def _read_children(site, root, active):
    expected = expected_apps(site)
    wiring_root = root / WIRING
    wiring_paths = {path.relative_to(wiring_root).as_posix() for path in wiring_root.glob("*/*.yaml")}
    require(wiring_paths == {f"{scope}/{app}.yaml" for scope, app in expected},
            "child Application inventory differs from the declared topology")
    require(isinstance(active, list) and len(active) == len(set(active))
            and set(active) <= wiring_paths and "management/platform-operators.yaml" in active,
            "bootstrap enrollment must name distinct, existing child Applications and include platform operators")

    permitted_images = {
        site.release["images"]["smoke"], site.timescape_image,
        *(site.release["isovalent"][name] for name in ("clife", "clickhouse")),
        f"{site.mirror}/{site.release['images']['portworx']}",
        f"{site.mirror}/{site.release['openshift']['operatorIndex']}:v{site.minor}",
        site.release_image,
    }
    owned = set()
    for (scope, app), folder in expected.items():
        doc = read_yaml(wiring_root / scope / f"{app}.yaml")
        _check_app(site, doc, app, folder, scope, "default")
        manifests = sorted((root / folder).glob("*.yaml"))
        require(manifests, f"{app}: child folder is empty")
        for path in manifests:
            body = read_yaml(path)
            kind = body["kind"]
            metadata = body["metadata"]
            identity = (scope, body["apiVersion"].split("/", 1)[0], kind,
                        metadata.get("namespace", ""), metadata["name"])
            require(kind not in FORBIDDEN, f"{app}: unsupported resource kind {kind}")
            require(identity not in owned, f"{app}: resource has multiple Application owners: {identity}")
            owned.add(identity)
            for key, value in _entries(body):
                require(key != "argocd.argoproj.io/hook", f"{app}: sync hooks are excluded")
                if key == "image" and isinstance(value, str):
                    require(value in permitted_images, f"{app}: image is outside the release declaration")
    return set(expected.values())


def _check_bgp(site, path, instance, link, advertising_scope):
    require(instance["localASN"] == link.asn, f"{advertising_scope}: wrong speaker ASN")
    peers = instance["peers"]
    require({item["peerAddress"] for item in peers} == {str(ip) for pair in link.peers for ip in pair}
            and len(peers) == 4 and all(peer["peerASN"] == site.fabric["asn"] for peer in peers),
            f"{advertising_scope}: expected two fabric peers per family")
    configs = {doc["metadata"]["name"]: doc["spec"]
               for candidate in path.glob("*.yaml") if (doc := read_yaml(candidate))["kind"] == "IsovalentBGPPeerConfig"}
    policies = {doc["metadata"]["name"]: doc["spec"]
                for candidate in path.glob("*.yaml") if (doc := read_yaml(candidate))["kind"] == "IsovalentBGPPolicy"}
    for peer in peers:
        config = configs[peer["peerConfigRef"]["name"]]
        family, = config["families"]
        version = ip_address(peer["peerAddress"]).version
        require(family["afi"] == f"ipv{version}" and family["safi"] == "unicast",
                f"{advertising_scope}: peer transport and address family disagree")
        policy = policies[family["importPolicyRef"]["name"]]["import"]["statements"][0]
        if advertising_scope.startswith("management/"):
            tenant = next(tenant for tenant in site.tenants if tenant.name == advertising_scope.split("/")[1])
            expected = str(tenant.worker.networks[0 if version == 4 else 1])
            require(config.get("transport", {}).get("sourceInterface") == f"{site.tenant_bond['name']}.{link.vlan}",
                    f"{advertising_scope}: management BGP must source the API VLAN interface")
            label = f"control-plane-ingress-{tenant.name}-kube-api-peering"
        else:
            tenant = next(tenant for tenant in site.tenants if tenant.name == advertising_scope)
            address = tenant.api_vips[0 if version == 4 else 1]
            expected = f"{address}/{address.max_prefixlen}"
            require("transport" not in config, f"{advertising_scope}: workers must peer from their guest interfaces")
            label = instance["name"]
        require(family["advertisements"]["matchLabels"] == {"advertise": label},
                f"{advertising_scope}: peer selects an unrelated advertisement")
        require(policy["actions"].get("routeAction") == "Accept"
                and policy["conditions"][f"prefixesV{version}"]["matches"] == [{"prefix": expected}],
                f"{advertising_scope}: imports must be confined to the declared path")


def _check_lifecycle(root, site, tenant):
    name = tenant.name
    base = root / PARENT / "60-hosted-clusters" / name
    worker = read_yaml(base / "workers/nodepool.yaml")
    hc = read_yaml(base / "control-plane/hostedcluster.yaml")
    require(hc["metadata"] == {
        "name": name, "namespace": tenant.namespace,
        "annotations": {"argocd.argoproj.io/sync-wave": "10"},
    }, f"{name}: HostedCluster identity differs")
    for doc in worker, hc:
        require(doc["spec"]["release"]["image"] == site.release_image, f"{name}: Hosted Cluster release mismatch")
    ws, hs = worker["spec"], hc["spec"]
    require(hs["networking"]["networkType"] == "Other"
            and hs["networking"]["clusterNetwork"] == cluster_network(tenant.pod_networks)
            and [net["cidr"] for net in hs["networking"]["serviceNetwork"]] == text(tenant.service_networks),
            f"{name}: HostedCluster networking differs from the declared dual-stack networks")
    require(hs["platform"]["type"] == "KubeVirt"
            and not hs["platform"]["kubevirt"].get("baseDomainPassthrough")
            and hs["dns"]["baseDomain"] == site.base_domain,
            f"{name}: HostedCluster must own its declared base domain")
    require(hs["imageContentSources"] == site.mirrors, f"{name}: HostedCluster image mirrors differ")
    require({item["service"]: (item["servicePublishingStrategy"]["type"],
                               item["servicePublishingStrategy"]["route"]["hostname"])
             for item in hs["services"]} == {
                 service: ("Route", site.hostname(prefix, tenant)) for service, prefix in (
                     ("APIServer", "api"), ("OAuthServer", "oauth"), ("Konnectivity", "konnectivity"),
                     ("Ignition", "ignition"),
                 )}, f"{name}: hosted endpoints must use the declared API domain")
    virtualization = ws["platform"]["kubevirt"]
    require(ws["clusterName"] == name and ws["replicas"] == tenant.replicas and ws["platform"]["type"] == "KubeVirt"
            and virtualization["additionalNetworks"] == [{"name": tenant.attachment}]
            and virtualization["attachDefaultNetwork"] is False
            and virtualization["rootVolume"]["persistent"]["storageClass"] == site.defaults["storage"]["worker"],
            f"{name}: NodePool ownership, replicas, attachment or storage differs")
    nad = read_yaml(base / "workers/network-attachment.yaml")
    require(nad["metadata"]["namespace"] == tenant.worker_namespace, f"{name}: worker NAD namespace differs")
    dhcp = root / NETWORK / "l2bridge/dhcp" / name
    for doc in nad, read_yaml(dhcp / "dhcp-server-network.yaml"):
        config = json.loads(doc["spec"]["config"])
        require(doc["metadata"]["name"] == tenant.attachment and config["type"] == "cnv-bridge"
                and config["bridge"] == tenant.worker.bridge and "ipam" not in config,
                f"{name}: Multus must pass through the tenant Ethernet bridge")
    kea = json.loads(read_yaml(dhcp / "dhcp-server-config.yaml")["data"]["kea-dhcp4.conf"])
    scope, = kea["Dhcp4"]["subnet4"]
    start, stop = [tenant.worker.host(offset)[0] for offset in tenant.dhcp_range]
    require(scope["subnet"] == str(tenant.worker.networks[0]) and scope["pools"] == [{"pool": f"{start} - {stop}"}],
            f"{name}: DHCP does not serve the worker link")
    vm = read_yaml(dhcp / "dhcp-server-vm.yaml")["spec"]
    require(vm["runStrategy"] == "Manual"
            and vm["template"]["spec"]["networks"][0]["multus"]["networkName"] == tenant.attachment,
            f"{name}: DHCP VM must attach to the same worker VLAN and start manually")


def _check_tenant(root, site, tenant):
    name = tenant.name
    base = root / NETWORK / name
    bridge_policy = read_yaml(base / "worker-bridge.yaml")["spec"]
    interfaces = bridge_policy["desiredState"]["interfaces"]
    require(bridge_policy["nodeSelector"] == {LABEL: "enabled"}
            and {interface["type"] for interface in interfaces} == {"vlan", "linux-bridge"}
            and all(len(interface[f"ipv{version}"]) == 1 and not interface[f"ipv{version}"]["enabled"]
                    for version in (4, 6) for interface in interfaces),
            f"{name}: management transport on worker VLAN must remain Layer 2 only")
    vlan, bridge = (next(i for i in interfaces if i["type"] == kind) for kind in ("vlan", "linux-bridge"))
    require(vlan["vlan"] == {"base-iface": site.tenant_bond["name"], "id": tenant.worker.vlan}
            and bridge["name"] == tenant.worker.bridge and bridge["bridge"]["port"] == [{"name": vlan["name"]}],
            f"{name}: worker bridge and VLAN attachment disagree")
    host_links = {doc["spec"]["nodeSelector"]["kubernetes.io/hostname"]: doc["spec"]["desiredState"]["interfaces"][0]
                  for path in base.glob("nncp-*.yaml") if (doc := read_yaml(path))}
    require(set(host_links) == set(site.nodes_names), f"{name}: all management hosts must have API peering links")
    for index, hostname in enumerate(site.nodes_names):
        interface = host_links[hostname]
        expected = tenant.api.host(tenant.api_node_offset + index)
        require(interface["vlan"] == {"base-iface": site.tenant_bond["name"], "id": tenant.api.vlan}
                and [interface[f"ipv{value.version}"]["address"][0]["ip"] for value in expected] == text(expected),
                f"{name}: API SVI transport binding disagrees for {hostname}")

    domain = root / "tenant-clusters" / name / "30-platform-infrastructure/networking"
    bgp = read_yaml(domain / "bgp/bgp-cluster-config-bgp.yaml")["spec"]
    require(bgp["nodeSelector"] == {"matchLabels": {"kubernetes.io/os": "linux"}},
            f"{name}: tenant worker speakers must select Linux worker nodes")
    instance, = bgp["bgpInstances"]
    _check_bgp(site, domain / "bgp", instance, tenant.worker, name)
    advertisement = read_yaml(domain / "bgp" / f"bgp-advertisement-{tenant.attachment}-advertisement.yaml")
    require(advertisement["metadata"]["labels"]["advertise"] == instance["name"]
            and advertisement["spec"]["advertisements"][0]["selector"] == {
                "matchLabels": {SERVICE_POOL_LABEL: f"{name}-ingress"},
            }, f"{name}: worker advertisement must select the tenant ingress Service")
    service = read_yaml(domain / "ingress/service-router-apps-default.yaml")
    require(service["spec"]["ipFamilies"] == ["IPv4", "IPv6"] and service["spec"]["ipFamilyPolicy"] == "RequireDualStack"
            and service["metadata"]["annotations"]["lbipam.cilium.io/ips"] == ",".join(text(tenant.app_vips)),
            f"{name}: ingress must request both declared VIPs")
    app_pool = read_yaml(domain / "ingress" / f"lb-ip-pool-lb-ipam-{name}-ingress.yaml")["spec"]
    require(app_pool["blocks"] == [{"cidr": str(net)} for net in tenant.app_pools],
            f"{name}: guest ingress pool differs from its declared ranges")
    api_pool = read_yaml(root / PARENT / "60-hosted-clusters" / name / "control-plane"
                         / f"lb-ip-pool-control-plane-ingress-{name}-vip-pool.yaml")["spec"]
    require(api_pool["blocks"] == [{"cidr": f"{ip}/{ip.max_prefixlen}"} for ip in tenant.api_vips]
            and api_pool["serviceSelector"] == {"matchLabels": {API_LABEL: name}},
            f"{name}: API pool must expose only the management-owned endpoints")

    network = read_yaml(domain / "cilium/network.yaml")["spec"]
    clife = read_yaml(domain / "clife/deployment-clife-controller-manager.yaml")
    containers = clife["spec"]["template"]["spec"]["containers"]
    manager = next(container for container in containers if container["name"] == "manager")
    endpoints = [entry.get("value") for entry in manager["env"] if entry["name"] == "KUBERNETES_SERVICE_HOST"]
    require(endpoints == [site.hostname("api", tenant)], f"{name}: CLIFE must target its own hosted API")
    cilium_config = read_yaml(domain / "cilium/cilium-config.yaml")
    require("namespace" not in cilium_config["metadata"], f"{name}: CiliumConfig is cluster scoped")
    cilium = cilium_config["spec"]
    require(network["defaultNetwork"] == {"type": "Cilium"} and network["deployKubeProxy"] is False
            and network["clusterNetwork"] == cluster_network(tenant.pod_networks)
            and network["serviceNetwork"] == text(tenant.service_networks)
            and cilium["ipv4"]["enabled"] and cilium["ipv6"]["enabled"]
            and cilium["k8sServiceHost"] == site.hostname("api", tenant)
            and cilium["ipam"]["operator"]["clusterPoolIPv4PodCIDRList"] == [str(tenant.pod_networks[0])]
            and cilium["ipam"]["operator"]["clusterPoolIPv6PodCIDRList"] == [str(tenant.pod_networks[1])],
            f"{name}: Cilium, guest Network and HostedCluster networking disagree")
    _check_lifecycle(root, site, tenant)


def validate(root, site):
    require({entry.name for entry in root.iterdir()} == ROOTS, "unexpected GitOps output root")
    require(not any(path.is_symlink() for path in root.rglob("*")), "GitOps output must be regular files")
    _check_app(site, read_yaml(root / BOOTSTRAP / "root-application.yaml"), site.name, WIRING,
               "management", ARGO_NAMESPACE)
    aggregation = root / WIRING / "kustomization.yaml"
    require([path for path in root.rglob("kustomization.yaml")] == [aggregation],
            "only the bootstrap Kustomization may assemble resources")
    active = read_yaml(aggregation)
    require(active["kind"] == "Kustomization", "invalid bootstrap Kustomization")
    paths = _read_children(site, root, active["resources"])
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        rel = PurePosixPath(path.relative_to(root))
        folder = rel.parent.as_posix()
        if path.suffix in {".yaml", ".yml"} and rel.parts[0] != BOOTSTRAP:
            require(folder in paths and path.suffix == ".yaml", f"{rel}: manifest outside a direct child folder")
        else:
            require(path.suffix in {".md", ".yaml"}, f"{rel}: unsupported output file")

    speakers = root / NETWORK / "peering"
    management = read_yaml(speakers / "cluster-config.yaml")["spec"]
    selectors = management["nodeSelector"]["matchExpressions"]
    require(selectors == [{"key": "kubernetes.io/hostname", "operator": "In", "values": site.nodes_names}],
            "management BGP must select the declared management nodes")
    instances = {instance["name"]: instance for instance in management["bgpInstances"]}
    require(len(instances) == len(site.tenants), "management BGP must contain one instance per tenant API link")
    for tenant in site.tenants:
        _check_bgp(site, speakers, instances[f"mgmt-{tenant.name}-kube-api-peering"], tenant.api,
                   f"management/{tenant.name}")
        _check_tenant(root, site, tenant)
    return len(paths)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="Rendered GitOps root")
    parser.add_argument("--platform-root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        children = validate(args.root.resolve(), management_site(resolve(args.platform_root)))
    except (OSError, ValueError, TypeError, KeyError, StopIteration, yaml.YAMLError) as exc:
        parser.exit(1, f"INVALID: {exc}\n")
    print(f"VALID: {children} pure-WET Application folders with declared dual-stack L2Bridge semantics")


if __name__ == "__main__":
    main()
