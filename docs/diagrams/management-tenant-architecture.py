#!/usr/bin/env python3
"""Generate the management-cluster construct for COMPOSITION_MODEL.md."""

from diagram_theme import write_diagram


NODES = [
    {"id": "gitops", "x": 170, "y": 210, "width": 760, "height": 155, "kind": "target",
     "title": "openshift-gitops · band 00", "bullets": ["root Application + manual child Applications", "management and registered tenant destinations", "band order; readiness stays controller-owned"]},
    {"id": "cnv", "x": 55, "y": 475, "width": 310, "height": 175, "kind": "runtime",
     "title": "openshift-cnv", "bullets": ["HyperConverged operand", "KubeVirt + CDI controllers", "VM + DataVolume APIs"]},
    {"id": "mce", "x": 395, "y": 475, "width": 310, "height": 175, "kind": "runtime",
     "title": "multicluster-engine", "bullets": ["MultiClusterEngine operand", "enables HyperShift controllers", "HostedCluster + NodePool APIs"]},
    {"id": "network", "x": 735, "y": 475, "width": 310, "height": 175, "kind": "runtime",
     "title": "Network platform · band 30", "bullets": ["NMState: bond, VLANs, bridges", "management BGP peering", "Portworx CSI · optional DHCP"]},
    {"id": "handoff", "x": 170, "y": 770, "width": 760, "height": 155, "kind": "author",
     "title": "Tenant lifecycle handoff · band 60", "bullets": ["HostedCluster, NodePool + worker NAD", "router VIP pool + BGP advertisement", "tenant realization continues in the next view"]},
]

EDGES = [
    {"relation": "delivery", "points": [(330, 365), (330, 475)], "directed": True, "label": "band 10", "label_at": (330, 410)},
    {"relation": "delivery", "points": [(550, 365), (550, 475)], "directed": True, "label": "band 10", "label_at": (550, 410)},
    {"relation": "delivery", "points": [(750, 365), (750, 415), (890, 415), (890, 475)], "directed": True, "label": "band 30", "label_at": (820, 410)},
    {"relation": "api", "points": [(210, 650), (210, 710), (390, 710), (390, 770)], "directed": True, "label": "VM APIs", "label_at": (300, 705)},
    {"relation": "api", "points": [(550, 650), (550, 770)], "directed": True, "label": "HCP APIs", "label_at": (550, 705)},
    {"relation": "api", "points": [(890, 650), (890, 710), (710, 710), (710, 770)], "directed": True, "label": "network + storage", "label_at": (800, 705)},
]

if __name__ == "__main__":
    write_diagram(
        __file__, "management-tenant-architecture.svg",
        title="Management cluster before a tenant exists",
        subtitle="GitOps, virtualization, hosted-control-plane and network bands prepare the APIs a tenant needs.",
        description="The management OpenShift cluster contains Argo CD, OpenShift Virtualization, MultiCluster Engine with HyperShift, and the band 30 platform infrastructure: NMState host networking, Cilium BGP and LB-IPAM, Portworx CSI and optional DHCP. Their APIs establish the prerequisites for the band 60 HostedCluster and NodePool. Tenant runtime internals are shown in the tenant drill-down instead.",
        width=1100, height=1030,
        zones=[
            {"id": "management", "x": 20, "y": 105, "width": 1060, "height": 860, "label": "Management OpenShift cluster boundary", "note": "Internal tenant runtime is shown in the tenant drill-down."},
            {"id": "gitops", "x": 145, "y": 160, "width": 810, "height": 235, "label": "Desired-state owner"},
            {"id": "platform", "x": 30, "y": 425, "width": 1040, "height": 255, "label": "Operands and APIs"},
            {"id": "handoff", "x": 145, "y": 720, "width": 810, "height": 245, "label": "Tenant handoff"},
        ], nodes=NODES, edges=EDGES, legend=["delivery", "api"],
    )
