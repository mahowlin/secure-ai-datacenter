#!/usr/bin/env python3
"""Generate the L2Bridge worker boot sequence for HCP_MULTUS_DHCP.md."""

from diagram_theme import write_diagram

NODES = [
    {"id": "objects", "x": 50, "y": 185, "width": 260, "height": 150, "kind": "target", "title": "NodePool + KubeVirt", "lines": ["replicas: 2 · no pod network", "VM, RWX disk + user data"]},
    {"id": "multus", "x": 420, "y": 185, "width": 260, "height": 150, "kind": "runtime", "title": "tenant-a-workers NAD", "lines": ["cnv-bridge on br-2402", "sole worker NIC"]},
    {"id": "dhcp", "x": 790, "y": 185, "width": 260, "height": 150, "kind": "runtime", "title": "Kea DHCP VM, same bridge", "lines": ["DHCPv4 DORA · lease PVC", "IPv6 by fabric RA / SLAAC"]},
    {"id": "ignition", "x": 50, "y": 470, "width": 260, "height": 150, "kind": "runtime", "title": "Ignition Route", "lines": ["worker-originated TLS", "full worker config"]},
    {"id": "api", "x": 420, "y": 470, "width": 260, "height": 150, "kind": "runtime", "title": "Hosted API Route", "lines": ["bootstrap + CSR", "Node registration"]},
    {"id": "ready", "x": 800, "y": 490, "width": 250, "height": 110, "kind": "target", "title": "Worker Ready", "lines": ["guest Cilium via CLIFE"]},
    {"id": "services", "x": 40, "y": 810, "width": 300, "height": 150, "kind": "external", "title": "Boot dependencies", "lines": ["DNS, NTP + site registry", "default route to leaf SVI"]},
    {"id": "publication", "x": 400, "y": 800, "width": 300, "height": 170, "kind": "runtime", "title": "Management publication", "lines": ["router VIP from LB-IPAM", "management BGP over 2401", "separate from worker BGP"]},
    {"id": "konnect", "x": 760, "y": 810, "width": 300, "height": 150, "kind": "runtime", "title": "Konnectivity after boot", "lines": ["worker agent dials out", "reverse logical requests"]},
]

EDGES = [
    {"relation": "api", "points": [(310, 260), (420, 260)], "directed": True},
    {"relation": "protocol", "points": [(680, 260), (790, 260)], "directed": True, "label": "DORA", "label_at": (735, 244)},
    {"relation": "protocol", "points": [(920, 335), (920, 400), (180, 400), (180, 470)], "directed": True, "label": "GET", "label_at": (550, 393)},
    {"relation": "protocol", "points": [(310, 545), (420, 545)], "directed": True, "label": "TLS", "label_at": (365, 529)},
    {"relation": "api", "points": [(680, 545), (800, 545)], "directed": True, "label": "join", "label_at": (740, 529)},
    {"relation": "protocol", "points": [(310, 810), (310, 740), (180, 740), (180, 620)], "directed": True, "label": "required before Ready", "label_at": (245, 733)},
    {"relation": "protocol", "points": [(550, 800), (550, 620)], "directed": True, "label": "published VIP", "label_at": (620, 710)},
    {"relation": "protocol", "points": [(910, 810), (910, 700), (925, 700), (925, 600)], "directed": True, "label": "after join", "label_at": (980, 690)},
]

if __name__ == "__main__":
    write_diagram(__file__, "hcp-multus-dhcp-boot-control.svg",
        title="L2Bridge worker boot ordering",
        subtitle="Worker and DHCP VM share one bridge NAD; boot still needs DORA, Ignition and API before Konnectivity.",
        description="Declared dual-stack L2Bridge worker boot ordering: the NodePool creates KubeVirt workers whose only NIC uses the tenant bridge NAD, the Kea DHCP VM on the same bridge leases IPv4 while the fabric supplies IPv6 router advertisements, and the worker then reaches Ignition and the hosted API through the management-published router VIP before Konnectivity starts.",
        width=1100, height=1045,
        zones=[
            {"id": "boot", "x": 20, "y": 110, "width": 1060, "height": 545, "label": "Worker-originated boot sequence"},
            {"id": "owners", "x": 20, "y": 750, "width": 1060, "height": 230, "label": "Supporting path owners"},
        ], nodes=NODES, edges=EDGES, legend=["api", "protocol"])
