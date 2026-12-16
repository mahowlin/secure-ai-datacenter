#!/usr/bin/env python3
"""Show worker bootstrap dependencies and later Konnectivity direction."""

from diagram_theme import write_diagram


NODES = [
    {"id": "worker-boot", "x": 45, "y": 160, "width": 200, "height": 115, "kind": "target",
     "title": "Booting worker", "lines": ["DHCP lease on bridge", "not registered yet", "no Konnectivity yet"]},
    {"id": "service-edge", "x": 320, "y": 150, "width": 220, "height": 135, "kind": "runtime",
     "title": "ACI tenant VRF", "lines": ["default route → leaf", "VRF routes the VIP", "mgmt BGP next hop"]},
    {"id": "hosted-services", "x": 720, "y": 115, "width": 260, "height": 95, "kind": "author",
     "title": "Hosted endpoints", "lines": ["Ignition Route", "API Route · router VIP"]},
    {"id": "external-services", "x": 720, "y": 235, "width": 260, "height": 95, "kind": "external",
     "title": "External dependencies", "lines": ["DNS · NTP", "site registry"]},
    {"id": "worker-agent", "x": 55, "y": 455, "width": 220, "height": 100, "kind": "target",
     "title": "Ready worker", "lines": ["Konnectivity agent", "initiates the channel"]},
    {"id": "konnectivity", "x": 400, "y": 455, "width": 220, "height": 100, "kind": "runtime",
     "title": "Konnectivity server", "lines": ["accepts outbound mTLS", "relays later requests"]},
    {"id": "control-client", "x": 760, "y": 455, "width": 240, "height": 100, "kind": "author",
     "title": "Control-plane client", "lines": ["uses existing channel", "never dials worker directly"]},
]

EDGES = [
    {"relation": "protocol", "points": [(245, 217), (320, 217)], "directed": True},
    {"relation": "protocol", "points": [(540, 195), (630, 195), (630, 162), (720, 162)], "directed": True,
     "label": "Ignition + API", "label_at": (630, 150), "label_size": 10.0},
    {"relation": "protocol", "points": [(540, 245), (630, 245), (630, 282), (720, 282)], "directed": True,
     "label": "DNS · NTP · images", "label_at": (630, 302), "label_size": 9.5},
    {"relation": "protocol", "points": [(275, 490), (400, 490)], "directed": True,
     "label": "outbound mTLS", "label_at": (337, 482), "label_size": 10.0},
    {"relation": "api", "points": [(760, 525), (620, 525)], "directed": True,
     "label": "logical request", "label_at": (690, 517), "label_size": 10.0},
    {"relation": "api", "points": [(400, 525), (275, 525)], "directed": True},
]


if __name__ == "__main__":
    write_diagram(
        __file__,
        "hcp-konnectivity-direction.svg",
        title="Worker bootstrap and control-plane communication",
        subtitle="Bootstrap paths must work first; Konnectivity later uses a worker-established channel.",
        description="Before registration, a worker uses its DHCP default route through the ACI tenant VRF to reach the management-published router VIP for Ignition and the hosted Kubernetes API, and also needs DNS, NTP and the site registry. After bootstrap, the Konnectivity agent opens an outbound mTLS channel to the hosted server. Control-plane clients then use that existing channel for logical requests to the worker.",
        width=1040,
        height=640,
        zones=[
            {"id": "bootstrap", "x": 20, "y": 105, "width": 1000, "height": 255,
             "label": "Before Node registration", "fill": "#F2ECFF", "stroke": "#8B6BD9"},
            {"id": "established", "x": 20, "y": 390, "width": 1000, "height": 185,
             "label": "After bootstrap and Node registration", "fill": "#E8F2FF", "stroke": "#5B8DEF"},
        ],
        nodes=NODES,
        edges=EDGES,
        legend=["protocol", "api"],
    )
