#!/usr/bin/env python3
"""Generate the hosted-tenant drill-down for COMPOSITION_MODEL.md."""

from diagram_theme import write_diagram


NODES = [
    {"id": "intent", "x": 55, "y": 165, "width": 300, "height": 165, "kind": "author",
     "title": "Tenant inputs", "bullets": ["replicas from the cluster file", "VLANs, CIDRs, VIPs + ASNs", "release + storage class"]},
    {"id": "lifecycle", "x": 420, "y": 165, "width": 625, "height": 165, "kind": "target",
     "title": "Band 60 · clusters-tenant-a", "bullets": ["HostedCluster: dual-stack, Route publishing, CNI Other", "NodePool: KubeVirt workers on the tenant bridge NAD", "HyperShift and OpenShift Virtualization own realization"]},
    {"id": "control", "x": 55, "y": 475, "width": 475, "height": 260, "kind": "runtime",
     "title": "Hosted control-plane namespace", "bullets": ["HyperShift-owned HCP namespace", "etcd + kube-apiserver", "controller-manager + scheduler", "OAuth, Ignition + Konnectivity", "published as Routes on the router VIP", "management pod network"]},
    {"id": "workers", "x": 570, "y": 475, "width": 475, "height": 260, "kind": "runtime",
     "title": "KubeVirt worker realization", "bullets": ["NodePool worker intent", "VirtualMachine objects", "virt-launcher pods", "RWX block root disks", "one bridge NIC, no pod network", "VMs register as guest nodes"]},
    {"id": "guest", "x": 170, "y": 885, "width": 760, "height": 205, "kind": "target",
     "title": "Hosted tenant OpenShift cluster", "bullets": ["API endpoint served by hosted control-plane components", "schedulable nodes are KubeVirt worker VMs", "tenant band 30: CLIFE, Cilium, BGP + ingress; band 70: apps", "runtime health requires separate validation"]},
]

EDGES = [
    {"relation": "delivery", "points": [(355, 247), (420, 247)], "directed": True, "label": "renders", "label_at": (387, 230)},
    {"relation": "api", "points": [(620, 330), (620, 390), (420, 390), (420, 475)], "directed": True, "label": "HostedCluster", "label_at": (520, 385)},
    {"relation": "api", "points": [(845, 330), (845, 475)], "directed": True, "label": "NodePool + KubeVirt", "label_at": (845, 385)},
    {"relation": "api", "points": [(292, 735), (292, 810), (450, 810), (450, 885)], "directed": True, "label": "hosted API", "label_at": (371, 805)},
    {"relation": "api", "points": [(807, 735), (807, 810), (650, 810), (650, 885)], "directed": True, "label": "node registration", "label_at": (728, 805)},
]

if __name__ == "__main__":
    write_diagram(
        __file__, "hosted-tenant-realization.svg",
        title="Hosted tenant: control plane, workers, guest",
        subtitle="Hosted control-plane pods and KubeVirt worker VMs are sibling runtime building blocks with different owners.",
        description="The tenant inputs render a HostedCluster and NodePool in band 60. HyperShift creates a hosted-control-plane namespace with API, etcd, controller, OAuth, Ignition and Konnectivity components published as Routes. OpenShift Virtualization creates VirtualMachines, virt-launcher pods and RWX block worker disks attached to the tenant bridge. The hosted API and registered worker VMs form the guest cluster, whose own networking and applications are synced from tenant-clusters.",
        width=1100, height=1185,
        zones=[
            {"id": "desired", "x": 25, "y": 105, "width": 1050, "height": 255, "label": "Tenant desired state on management OpenShift"},
            {"id": "runtime", "x": 25, "y": 400, "width": 1050, "height": 365, "label": "Runtime on management", "note": "Packet paths: HCP L2Bridge guide."},
            {"id": "guest", "x": 145, "y": 835, "width": 810, "height": 285, "label": "Guest-cluster boundary"},
        ], nodes=NODES, edges=EDGES, legend=["delivery", "api"],
    )
