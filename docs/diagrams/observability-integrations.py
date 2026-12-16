#!/usr/bin/env python3
"""Generate the management observability bands for INTEGRATIONS.md."""

from diagram_theme import write_diagram


NODES = [
    {"id": "cilium", "x": 35, "y": 165, "width": 250, "height": 155, "kind": "runtime",
     "title": "Management Cilium", "bullets": ["Hubble flows", "identities + nodes", "network policies"]},
    {"id": "tetragon", "x": 35, "y": 465, "width": 250, "height": 155, "kind": "runtime",
     "title": "Tetragon · band 40", "bullets": ["runtime security", "optional band", "example TracingPolicy"]},
    {"id": "export", "x": 360, "y": 300, "width": 280, "height": 185, "kind": "external",
     "title": "Timescape export", "bullets": ["push API · port 4260", "stream API · port 4261", "site-configured export"]},
    {"id": "lite", "x": 665, "y": 210, "width": 395, "height": 215, "kind": "target",
     "title": "Hubble Timescape Lite · band 50", "bullets": ["ingester + Kubernetes importer", "ClickHouse sidecar (emptyDir)", "1 h flow retention in the example", "network policy restricts access"]},
    {"id": "monitoring", "x": 665, "y": 480, "width": 395, "height": 140, "kind": "target",
     "title": "OpenShift monitoring · band 50", "bullets": ["user workload monitoring enabled", "Timescape metrics Service"]},
    {"id": "tenant", "x": 280, "y": 755, "width": 540, "height": 150, "kind": "author",
     "title": "Each hosted tenant", "bullets": ["guest Cilium and monitoring are site-owned", "add an independent Timescape or exporter per tenant"]},
]

EDGES = [
    {"relation": "telemetry", "points": [(285, 290), (322, 290), (322, 360), (360, 360)], "directed": True, "label": "flows", "label_at": (322, 330)},
    {"relation": "api", "points": [(285, 190), (760, 190), (760, 210)], "directed": True, "label": "Kubernetes importer reads Cilium objects", "label_at": (475, 182)},
    {"relation": "telemetry", "points": [(640, 392), (652, 392), (652, 318), (665, 318)], "directed": True},
    {"relation": "telemetry", "points": [(862, 425), (862, 480)], "directed": True, "label": "metrics", "label_at": (925, 457)},
    {"relation": "trust", "points": [(550, 755), (550, 690), (500, 690), (500, 485)], "label": "separate tenant API", "label_at": (550, 690)},
]

if __name__ == "__main__":
    write_diagram(
        __file__, "observability-integrations.svg",
        title="Management observability and runtime security",
        subtitle="Optional bands 40 and 50 add Tetragon, Hubble Timescape Lite and user workload monitoring.",
        description="On the management cluster, Hubble Timescape Lite imports Cilium identities, nodes and policies from the Kubernetes API and accepts a site-configured Hubble flow export through its push and stream APIs. Optional Tetragon applies an example file-open TracingPolicy. Timescape Lite stores data in a ClickHouse sidecar with short example retention and exposes metrics to OpenShift user workload monitoring. Hosted tenants are separate Kubernetes APIs; their observability is site-owned or added per tenant.",
        width=1100, height=990,
        zones=[
            {"id": "sources", "x": 20, "y": 105, "width": 280, "height": 545, "label": "Management sources"},
            {"id": "store", "x": 650, "y": 105, "width": 430, "height": 545, "label": "Management band 50"},
            {"id": "tenants", "x": 250, "y": 705, "width": 600, "height": 220, "label": "Hosted tenant boundary"},
        ], nodes=NODES, edges=EDGES, legend=["telemetry", "api", "trust"],
    )
