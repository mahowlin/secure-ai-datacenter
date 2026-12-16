#!/usr/bin/env python3
"""Generate the reference composition input-to-deployment overview."""

from diagram_theme import write_diagram


NODES = [
    {
        "id": "clusters",
        "x": 50,
        "y": 170,
        "width": 310,
        "height": 160,
        "kind": "author",
        "title": "Cluster inventory",
        "bullets": [
            "data/clusters/ inventory file",
            "three hosts, NICs and bonds",
            "tenant-a and tenant-b replicas",
        ],
    },
    {
        "id": "network-defaults",
        "x": 395,
        "y": 170,
        "width": 310,
        "height": 160,
        "kind": "author",
        "title": "Networks and defaults",
        "bullets": [
            "data/networks/ catalogue",
            "dual-stack VLANs, VIPs and ASNs",
            "data/defaults/ site defaults",
        ],
    },
    {
        "id": "release",
        "x": 740,
        "y": 170,
        "width": 310,
        "height": 160,
        "kind": "author",
        "title": "Release and asset selection",
        "bullets": [
            "platform-release.yaml",
            "OpenShift 4.22 and mirror",
            "Cilium, CLIFE, Timescape",
        ],
    },
    {
        "id": "combine",
        "x": 170,
        "y": 445,
        "width": 760,
        "height": 195,
        "kind": "resolve",
        "title": "Combine and validate the reference composition",
        "bullets": [
            "Join inventory, networks, defaults and release into one typed site.",
            "Derive host, leaf, DHCP and VIP addresses from subnet offsets.",
            "Apply the example site, ACI and UCS defaults.",
            "Reject duplicate VLANs or ASNs, overlaps and mixed IP families.",
            "Validate before any renderer writes.",
            "Executable contract: scripts/resolver.py",
        ],
    },
    {
        "id": "aci-target",
        "x": 170,
        "y": 770,
        "width": 760,
        "height": 175,
        "kind": "target",
        "title": "ACI target",
        "bullets": [
            "Render: render-aci.py creates the review copy.",
            "Destination: secure-ai-fabric → data/<cluster>/ access, management, tenants",
            "Deploy: owning ACI pipeline validates, plans and applies reviewed NAC-ACI intent.",
            "Outcome: management EPG, tenant VRFs, SVIs and eBGP L3Outs.",
        ],
    },
    {
        "id": "ucs-target",
        "x": 170,
        "y": 970,
        "width": 760,
        "height": 175,
        "kind": "target",
        "title": "UCS target",
        "bullets": [
            "Render: render-ucs.py creates the review copy.",
            "Destination: secure-ai-compute → data/ucs/*.ezi.yaml",
            "Deploy: the Compute pipeline sends the reviewed intent to Intersight.",
            "Outcome: UCS policies and server profiles on the selected hardware.",
        ],
    },
    {
        "id": "ocp-target",
        "x": 170,
        "y": 1170,
        "width": 760,
        "height": 175,
        "kind": "target",
        "title": "OpenShift installation: portable or UCS",
        "bullets": [
            "Render: render-ocp.py creates the review copy.",
            "Destination: secure-ai-compute → data/openshift/<cluster>/",
            "Agent ISO with the vendor CLIFE Day 1 bundle.",
            "Site-owned boot or UCS virtual media.",
            "Outcome: three hosts run OpenShift with Isovalent Enterprise Platform.",
        ],
    },
    {
        "id": "gitops-target",
        "x": 170,
        "y": 1370,
        "width": 760,
        "height": 175,
        "kind": "target",
        "title": "Kubernetes and Argo CD target",
        "bullets": [
            "Render: render-gitops.py creates the review copy.",
            "Destination: secure-ai-gitops → seven numbered bands",
            "Deploy: one root Application; each child is synced manually.",
            "Outcome: management and tenant API objects, band by band.",
        ],
    },
]


EDGES = [
    {"relation": "delivery", "points": [(205, 330), (205, 360), (500, 360), (500, 445)], "directed": True},
    {"relation": "delivery", "points": [(550, 330), (550, 445)], "directed": True},
    {"relation": "delivery", "points": [(895, 330), (895, 375), (675, 375), (675, 445)], "directed": True},
    {
        "relation": "delivery",
        "points": [(550, 640), (550, 700), (120, 700), (120, 1458)],
        "label": "four parallel target deliveries",
        "label_at": (360, 695),
    },
    {"relation": "delivery", "points": [(120, 858), (170, 858)], "directed": True},
    {"relation": "delivery", "points": [(120, 1058), (170, 1058)], "directed": True},
    {"relation": "delivery", "points": [(120, 1258), (170, 1258)], "directed": True},
    {"relation": "delivery", "points": [(120, 1458), (170, 1458)], "directed": True},
]


if __name__ == "__main__":
    write_diagram(
        __file__,
        "composition-flow.svg",
        title="Reference composition to deployed configuration",
        subtitle="Maintained intent becomes exact target files; each destination owns how those files are applied.",
        description="Example site cluster, network, default and release input is combined into one resolved composition, then translated in parallel into exact ACI, UCS, OpenShift and GitOps repository paths. Each target repository owns its deployment mechanism. The Agent ISO boots through the site-owned process or UCS virtual media.",
        width=1100,
        height=1610,
        zones=[
            {
                "id": "input",
                "x": 25,
                "y": 105,
                "width": 1050,
                "height": 250,
                "label": "1. Example site input",
                "note": "Choose a composition; its names select the related data.",
            },
            {
                "id": "resolve",
                "x": 145,
                "y": 375,
                "width": 810,
                "height": 285,
                "label": "2. Combine and validate",
                "note": "One complete model.",
            },
            {
                "id": "targets",
                "x": 145,
                "y": 700,
                "width": 810,
                "height": 870,
                "label": "3. Translate, review and deploy in each owning system",
                "note": "These four deliveries are parallel outputs of the same resolved composition.",
            },
        ],
        nodes=NODES,
        edges=EDGES,
        legend=["delivery"],
    )
