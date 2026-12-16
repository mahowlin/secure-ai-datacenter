#!/usr/bin/env python3
"""Render NAC-ACI management access and isolated tenant L3Out inputs."""

import argparse
from ipaddress import ip_network
from pathlib import Path

import yaml

from artifacts import write_files, yaml_text
from resolver import resolve


def _access(site):
    name = site.name
    vlans = sorted([site.management.vlan, *(side.vlan for tenant in site.tenants
                                           for side in (tenant.api, tenant.worker))])
    return {"apic": {"access_policies": {
        "vlan_pools": [{"name": f"{name}-vlans", "allocation": "static",
                        "ranges": [{"from": vlan, "to": vlan} for vlan in vlans]}],
        "physical_domains": [{"name": f"{name}-hosts", "vlan_pool": f"{name}-vlans"}],
        "routed_domains": [{"name": f"{name}-routed", "vlan_pool": f"{name}-vlans"}],
    }}}


def _management(site):
    name = site.name
    access = site.fabric
    return {"apic": {"tenants": [{
        "name": name, "vrfs": [{"name": "management"}],
        "bridge_domains": [{
            "name": "management", "vrf": "management",
            "subnets": [{"ip": f"{ip}/{net.prefixlen}"} for ip, net in zip(site.gateways, site.management.networks)],
        }],
        "application_profiles": [{"name": "hosts", "endpoint_groups": [{
            "name": "management", "bridge_domain": "management",
            "physical_domains": [f"{name}-hosts"],
            "static_ports": [
                {"pod_id": access["pod"], "node_id": leaf, "port": port, "vlan": site.management.vlan,
                 "mode": "native"} for leaf in access["leafIds"] for port in access["serverPorts"]
            ],
        }]}],
    }]}}


def _side(site, tenant, management):
    side = "api" if management else "workers"
    link = tenant.api if management else tenant.worker
    if management:
        neighbors = [str(address) for index in range(len(site.nodes))
                     for address in link.host(tenant.api_node_offset + index)]
    else:
        neighbors = [str(network) for network in link.networks]

    interfaces = []
    for index, leaf in enumerate(site.fabric["leafIds"], 1):
        ipv4, ipv6 = link.cidr(index)
        interfaces.append({
            "node_id": leaf, "pod_id": site.fabric["pod"],
            "svi": True, "floating_svi": True, "vlan": link.vlan, "scope": "vrf",
            "ip": ipv4,
            # NAC renders ip_shared on a Floating SVI as an l3extIp child.
            # Use it for this leaf's IPv6 address, separate from the IPv4 gateway.
            "ip_shared": ipv6,
            "paths": [{"physical_domain": f"{site.name}-hosts", "floating_ip": link.cidr(3)[0]}],
            "bgp_peers": [{"ip": neighbor, "local_as": site.fabric["asn"], "remote_as": link.asn,
                           "bfd": management, "unicast_address_family": True,
                           "multicast_address_family": False} for neighbor in neighbors],
        })

    profile = {"name": side, "interfaces": interfaces}
    if management:
        profile["bfd_policy"] = "management-bfd"
    else:
        profile["nd_interface_policy"] = "worker-router-advertisements"
    return profile


def _tenant(site, tenant):
    api_allowed = [str(ip_network(str(address))) for address in tenant.api_vips]
    app_allowed = [str(ip_network(str(address))) for address in tenant.app_vips]
    worker_links = [str(net) for net in tenant.worker.networks]
    return {
        "name": tenant.name, "vrfs": [{"name": tenant.name}],
        "l3outs": [{
            "name": f"{tenant.name}-l2bridge",
            "vrf": tenant.name,
            "domain": f"{site.name}-routed",
            "bgp": {},
            "import_route_control_enforcement": True,
            "node_profiles": [{
                "name": "tenant-leaves",
                "nodes": [{"node_id": leaf, "pod_id": site.fabric["pod"],
                           "router_id": router, "router_id_as_loopback": False}
                          for leaf, router in zip(site.fabric["leafIds"], site.fabric["routerIds"])],
                "interface_profiles": [_side(site, tenant, True), _side(site, tenant, False)],
            }],
            "external_endpoint_groups": [
                {"name": name, "subnets": [{"prefix": prefix, "import_security": True,
                                            "import_route_control": True, "export_route_control": True}
                                           for prefix in cidrs],
                 "contracts": {"consumers": ["tenant-web"], "providers": ["tenant-web"]}}
                for name, cidrs in (("hosted-api", api_allowed), ("applications", app_allowed),
                                    ("worker-link", worker_links))
            ],
        }],
        "policies": {
            "bfd_interface_policies": [{
                "name": "management-bfd", "detection_multiplier": 5,
                "min_tx_interval": 999, "min_rx_interval": 999,
            }],
            "nd_interface_policies": [{
                "name": "worker-router-advertisements", "controller_state": [],
                "router_lifetime": 1800,
            }],
        },
        "filters": [{"name": "tenant-web", "entries": [
            {"name": f"tcp-{port}", "ethertype": "ip", "protocol": "tcp",
             "destination_from_port": port, "destination_to_port": port}
            for port in (80, 443)
        ]}],
        "contracts": [{"name": "tenant-web", "scope": "context",
                       "subjects": [{"name": "https", "filters": [{"filter": "tenant-web"}]}]}],
    }


def render(sites):
    result = {}
    for site in sites:
        base = site.name
        result[f"{base}/access.yml"] = yaml_text(_access(site))
        result[f"{base}/management.yml"] = yaml_text(_management(site))
        if site.tenants:
            result[f"{base}/tenants.yml"] = yaml_text({"apic": {
                "tenants": [_tenant(site, tenant) for tenant in site.tenants],
            }})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        files = render(resolve(args.root))
        if args.dry_run:
            for path, content in files.items():
                print(f"# {path}\n{content}")
        else:
            write_files(args.output, files)
    except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError) as exc:
        parser.exit(1, f"ERROR: {exc}\n")


if __name__ == "__main__":
    main()
