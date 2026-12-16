#!/usr/bin/env python3
"""Generate Easy IMM VLAN, vNIC and server profile policies."""

import argparse
from pathlib import Path

import yaml

from artifacts import write_files, yaml_text
from resolver import resolve


def render_ucs(sites):
    organization = sites[0].defaults["ucs"]["organization"]
    vlans, groups, lans, profiles = [], [], [], []
    for site in sites:
        settings = site.defaults["ucs"]
        management = site.management.vlan
        tagged = [link.vlan for tenant in site.tenants for link in (tenant.api, tenant.worker)]
        vlans.append({"name": f"{site.name}-vlan", "vlans": [
            {"name": f"vlan-{vlan}", "vlan_list": str(vlan), "auto_allow_on_uplinks": True,
             "multicast_policy": settings["multicastPolicy"]} for vlan in (management, *tagged)
        ]})
        families = [("management", site.management_bond["members"], [management])]
        if tagged:
            families.append(("tenant", site.tenant_bond["members"], tagged))
        for group, _, allowed in families:
            definition = {"name": f"{site.name}-{group}", "allowed_vlans": ",".join(map(str, allowed))}
            if group == "management":
                definition["native_vlan"] = management
            groups.append(definition)
        for node in site.nodes:
            vnics = []
            for index, (group, members, _) in enumerate(families):
                vnics.append({
                    "names": members, "cdn_source": "vnic", "enable_failover": False,
                    "mac_address_pools": [settings["macPool"]] * 2,
                    "ethernet_adapter_policy": settings["adapterPolicy"],
                    "ethernet_qos_policy": settings["qosPolicy"],
                    "ethernet_network_control_policy": settings["networkControlPolicy"],
                    "ethernet_network_group_policies": [f"{site.name}-{group}"],
                    "placement": {"pci_order": [2 * index, 2 * index + 1], "switch_ids": ["A", "B"],
                                  "automatic_slot_id_assignment": True, "automatic_pci_link_assignment": True},
                })
            lan = f"{node['name']}-lan"
            lans.append({"name": lan, "target_platform": "FIAttached", "vnics": vnics})
            profiles.append({"name": node["name"], "target_platform": "FIAttached",
                             "lan_connectivity_policy": lan,
                             "targets": [{"name": node["name"], "serial_number": node["serial"]}]})
    return {
        "vlan.ezi.yaml": yaml_text({organization: {"policies": {"vlan": vlans}}}),
        "ethernet_network_group.ezi.yaml": yaml_text({organization: {"policies": {"ethernet_network_group": groups}}}),
        "lan-connectivity.ezi.yaml": yaml_text({organization: {"policies": {"lan_connectivity": lans}}}),
        "server.ezi.yaml": yaml_text({organization: {"profiles": {"server": profiles}}}),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cluster")
    args = parser.parse_args()
    try:
        sites = [site for site in resolve(args.root) if not args.cluster or site.name == args.cluster]
        if not sites:
            raise ValueError("selected cluster is not declared")
        write_files(args.output, render_ucs(sites))
    except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError) as exc:
        parser.exit(1, f"ERROR: {exc}\n")


if __name__ == "__main__":
    main()
