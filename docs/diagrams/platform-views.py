#!/usr/bin/env python3
"""Architecture views for the declared example site; no live-state claim.

QUESTION: what system is composed, and what contracts connect its domains?
OWNERS: README.md, topology.md, architectures/COMPACT_BAREMETAL_INSTALL.md,
architectures/REGISTRY_CHAIN.md and INTEGRATIONS.md.
SPEC: each view lists compact device/runtime nodes, environment zones and explicit
network, API, storage, telemetry or artifact connections. Coordinates are presentation
only; VLANs, bonds, addresses and ASNs come from the maintained site YAML.
"""
from pathlib import Path
import re

import yaml

from diagram_theme import write_diagram, COLORS, RELATIONS

ROOT = Path(__file__).resolve().parents[2]
site = yaml.safe_load((ROOT / "data/networks/example-site.yaml").read_text())
cluster = yaml.safe_load((ROOT / "data/clusters/example-management.yaml").read_text())
fabric, mgmt, tenants = site["fabric"], site["management"], site["tenants"]
ta = tenants["tenant-a"]
mbond, tbond = cluster["managementBond"], cluster["tenantBond"]
leaves = " / ".join(str(x) for x in fabric["leafIds"])
api_vlans = " / ".join(str(t["apiLink"]["vlan"]) for t in tenants.values())
worker_vlans = " / ".join(str(t["workerLink"]["vlan"]) for t in tenants.values())
gw4 = mgmt["cidrs"][0].rsplit(".", 1)[0] + f".{mgmt['gatewayOffset']}"
gw6 = mgmt["cidrs"][1].split("/")[0] + f"{mgmt['gatewayOffset']}"
COLORS.update(cisco="#E6F4FC", openshift="#FFF0EF", storage="#FFF2DC")


def n(id, x, y, w, title, line="", kind="external"):
    return dict(id=id, x=x, y=y, width=w, height=66, kind=kind, title=title,
                lines=[line] if line else [], line_font_size=16, min_line_font_size=14)


def e(a, b, relation, label="", at=None, via=(), directed=False):
    v = dict(relation=relation, points=[a, *via, b], directed=directed)
    if label:
        v.update(label=label, label_at=at)
    return v


def z(id, x, y, w, h, label):
    return dict(id=id, x=x, y=y, width=w, height=h, label=label, fill_opacity=.25)


def draw(name, title, subtitle, nodes, edges, zones, height, width=900):
    write_diagram(__file__, name + ".svg", title=title, subtitle=subtitle,
                  description=subtitle + " Declared example architecture, not observed deployment. "
                  "Labels and adjacent ownership tables are the text alternative.",
                  width=width, height=height + 50, zones=zones, nodes=nodes, edges=edges, legend=[])
    path = Path(__file__).with_name(name + ".svg")
    text = path.read_text()
    legend = []
    for index, relation in enumerate(dict.fromkeys(x["relation"] for x in edges)):
        style = RELATIONS[relation]
        x = 40 + (index % 2) * 430
        y = height - 10 + (index // 2) * 27
        dash = f' stroke-dasharray="{style["dash"]}"' if style["dash"] else ""
        legend.append(f'<line x1="{x}" y1="{y}" x2="{x+34}" y2="{y}" stroke="{style["color"]}" '
                      f'stroke-width="3"{dash}/><text x="{x+44}" y="{y+5}" font-size="14" '
                      f'fill="#344563">{style["label"]}</text>')
    path.write_text(text.replace("</svg>", "".join(legend) + "</svg>"))


# Physical uplinks lead into the management cluster; hosted control planes stay inside it.
draw("platform-integration", "Secure OpenShift platform on bare metal",
     "Compact management cluster: fabric, host networking, storage, hosted clusters and GitOps.", [
         n("services", 30, 85, 290, "Site services", "DNS · NTP · site registry"),
         n("git", 680, 85, 220, "Git repository", "seven-band desired state"),
         n("leaf-m", 60, 260, 260, "Management EPG", f"leaves {leaves} · VLAN {mgmt['vlan']}", "cisco"),
         n("leaf-t", 360, 260, 280, "Tenant VRFs + L3Outs", f"leaves {leaves} · AS {fabric['asn']}", "cisco"),
         n("apic", 680, 260, 220, "APIC", "NAC-ACI as code", "cisco"),
         n("bond0", 60, 390, 260, f"{mbond['name']} · management", f"VLAN {mgmt['vlan']} · default route", "cisco"),
         n("bond1", 360, 390, 280, f"{tbond['name']} · tenant trunk", "VLANs " + " / ".join(
             str(v) for t in tenants.values() for v in (t["apiLink"]["vlan"], t["workerLink"]["vlan"])), "cisco"),
         n("hcp", 60, 530, 260, "MCE / HyperShift", "hosted control-plane pods", "openshift"),
         n("bgp", 360, 530, 280, "Isovalent Enterprise Platform", "Cilium CNI · policy · BGP", "cisco"),
         n("argo", 680, 530, 220, "Argo CD", "management + tenants", "openshift"),
         n("core", 60, 670, 260, "OpenShift Virtualization", "KubeVirt · NMState · Multus", "openshift"),
         n("guest", 360, 670, 280, "Hosted OpenShift", "KubeVirt worker VMs", "openshift"),
         n("observe", 680, 670, 220, "Tetragon + Timescape", "runtime + flow data", "cisco"),
         n("storage", 60, 790, 580, "Portworx CSI (swappable)", "RWX block volumes for worker VM disks", "storage"),
         n("base", 60, 895, 840, "OpenShift Container Platform + Isovalent Enterprise Platform",
           "three bare-metal servers · declared NICs · Cisco UCS policies", "openshift")], [
         e((290, 151), (290, 260), "protocol", "DNS / NTP / registry", (290, 194)),
         e((790, 151), (790, 260), "delivery", "fabric config", (790, 194), directed=True),
         e((190, 326), (190, 390), "protocol", f"VLAN {mgmt['vlan']}", (190, 365)),
         e((500, 326), (500, 390), "protocol", "tagged trunk", (500, 365)),
         e((900, 118), (900, 563), "delivery", "manual sync", (940, 470), via=[(940, 118), (940, 563)], directed=True),
         e((290, 456), (290, 530), "protocol", "node access", (290, 477)),
         e((500, 456), (500, 530), "protocol", "management BGP", (500, 500)),
         e((320, 563), (360, 703), "api", "API / tunnel", (340, 632), via=[(340, 563), (340, 703)]),
         e((640, 703), (640, 293), "protocol", "direct worker BGP", (660, 505), via=[(660, 703), (660, 293)]),
         e((500, 736), (500, 790), "telemetry", "PVC / PV", (500, 768)),
         e((790, 895), (790, 736), "telemetry", "flow export", (790, 820)),
     ], [z("fabric", 20, 205, 900, 150, "Cisco ACI fabric"), z("ocp", 20, 480, 900, 500, "Management OpenShift")],
     1015, width=1000)

# Management access and tenant peering use separate bonds and ACI constructs (tenant A shown).
draw("network-contract", "Management access and tenant peering are separate",
     "Tenant A example: declared host interfaces bound to ACI attachments and routing.", [
         n("site", 265, 85, 370, "Existing site network", "DNS / NTP / registry / client routes"),
         n("mgmtleaf", 60, 235, 330, "Management attachment", f"leaves {leaves} · VLAN {mgmt['vlan']}", "cisco"),
         n("tenantleaf", 510, 235, 330, "Tenant A routing", f"leaves {leaves} · AS {fabric['asn']}", "cisco"),
         n("mgtbond", 60, 405, 330, mbond["name"], " + ".join(mbond["members"]) + f" · {mgmt['cidrs'][0]} · dual stack", "cisco"),
         n("trunk", 510, 405, 330, f"{tbond['name']} · " + " + ".join(tbond["members"]),
           f"{tbond['name']}.{ta['apiLink']['vlan']} · {tbond['name']}.{ta['workerLink']['vlan']} → br-{ta['workerLink']['vlan']}", "cisco"),
         n("api", 60, 580, 330, "Management API / core services", f"gateway {gw4} · {gw6}", "openshift"),
         n("cp", 510, 580, 330, "Management Cilium BGP", f"AS {ta['apiLink']['asn']} · HCP router VIPs", "cisco"),
         n("hcp-pods", 60, 755, 330, "Hosted control-plane pods", "management pod network", "openshift"),
         n("vm", 510, 755, 330, "Tenant A worker VMs",
           f"on br-{ta['workerLink']['vlan']} · AS {ta['workerLink']['asn']}", "openshift")], [
         e((635, 118), (675, 235), "protocol", "existing site-edge routing", (760, 175), via=[(675, 118)]),
         e((265, 118), (225, 235), "protocol", "site management L3Out", (225, 175), via=[(225, 118)]),
         e((225, 301), (390, 438), "protocol", "untagged access", (330, 345), via=[(225, 340), (450, 340), (450, 438)]),
         e((675, 301), (675, 405), "protocol", f"VLANs {ta['apiLink']['vlan']} + {ta['workerLink']['vlan']}", (675, 360)),
         e((225, 471), (225, 580), "protocol", "bootstrap / service access", (225, 530)),
         e((675, 471), (675, 580), "protocol", f"{tbond['name']}.{ta['apiLink']['vlan']} BGP sessions", (675, 530)),
         e((225, 646), (225, 755), "api", "MCE / HyperShift", (225, 705)),
         e((510, 613), (390, 788), "api", "router Service → pods", (450, 705), via=[(450, 613), (450, 788)]),
         e((840, 788), (840, 438), "protocol", f"br-{ta['workerLink']['vlan']} · direct guest eBGP", (880, 705),
           via=[(880, 788), (880, 438)]),
     ], [z("aci", 20, 185, 900, 150, "ACI fabric"), z("hosts", 20, 355, 900, 485, "Physical OpenShift nodes")],
     890, width=1000)

# Install path: inputs → Agent ISO → site boot → OpenShift → manual GitOps.
draw("install-lifecycle", "From site network to running OpenShift",
     "Three compact servers: Agent-based install with Isovalent Enterprise Platform, then manual GitOps.", [
         n("services", 40, 100, 340, "Before first boot", "network · DNS · NTP · site registry"),
         n("inputs", 520, 100, 340, "Declared site inputs", "hosts · NICs · disks · release"),
         n("iso", 520, 290, 340, "Compute: Agent ISO", "installer + vendor CLIFE Day 1 bundle", "openshift"),
         n("hosts", 40, 290, 340, "Three bare-metal servers", "Cisco UCS or site BMC / media"),
         n("ocp", 40, 480, 340, "OpenShift cluster", "Isovalent Enterprise Platform (Cilium)", "openshift"),
         n("argo", 520, 480, 340, "Argo CD bootstrap", "root Application · manual child sync", "openshift")], [
         e((690, 166), (690, 290), "delivery", "validate → render → private stage", (690, 235), directed=True),
         e((520, 323), (380, 323), "delivery", "boot ISO", (450, 308), directed=True),
         e((210, 166), (210, 290), "protocol", "working before the cluster exists", (210, 235)),
         e((210, 356), (210, 480), "delivery", "bootstrap", (210, 425), directed=True),
         e((380, 513), (520, 513), "api", "then reconcile", (450, 498), directed=True),
     ], [], 620, width=1000)

# Image bytes flow from vendor sources through the site registry; consumers own their trust.
draw("registry-chain", "Image delivery: sources, registry, consumers",
     "The site registry exists before first boot; hosted workers pull through the tenant VRF.", [
         n("external", 255, 90, 390, "Vendor image sources", "OpenShift · operators · Isovalent"),
         n("site", 255, 245, 390, "Site registry", "mirrored by digest · site CA"),
         n("install", 55, 460, 290, "Agent install", "release mirror + trust", "openshift"),
         n("mgmt", 515, 460, 330, "Management cluster", "IDMS · catalog · trusted CA", "openshift"),
         n("hcp", 55, 630, 330, "Hosted control planes", "imageContentSources · CA bundle", "openshift"),
         n("workers", 515, 630, 330, "Hosted worker VMs", "pull through tenant VRF route", "openshift")], [
         e((450, 156), (450, 245), "supply", "mirror selected content", (450, 205), directed=True),
         e((300, 311), (200, 460), "supply", "first boot", (250, 362), via=[(300, 370), (200, 370)], directed=True),
         e((430, 311), (220, 630), "supply", "release payload", (430, 540), via=[(430, 600), (220, 600)], directed=True),
         e((560, 311), (680, 460), "supply", "operators + images", (620, 362), via=[(560, 370), (680, 370)], directed=True),
         e((645, 278), (845, 663), "supply", "image pull", (875, 560), via=[(875, 278), (875, 663)], directed=True),
     ], [z("hosting", 25, 405, 900, 310, "Consumers")], 770, width=1000)


# Reader entrypoint: conceptual composition, linked to implementation views.
def opening(name, title, nodes, edges, zones=(), height=480):
    path = write_diagram(__file__, name + ".svg", title=title, subtitle="",
                         description=title + ". Conceptual example; configuration detail is linked from the owning README.",
                         width=800, height=height, zones=list(zones), nodes=nodes, edges=edges, legend=[])
    svg = path.read_text()
    svg = re.sub(r'<text[^>]*class="(?:heading|subheading)"[^>]*>.*?</text>', "", svg)
    svg = re.sub(r' stroke-dasharray="[^"]*"', "", svg)
    svg = svg.replace(".edge-label{font:650 12.5px", ".edge-label{font:600 18px")
    svg = svg.replace("#4C6FFF", "#5E6C84")
    path.write_text(svg)


def o(id, x, y, w, title, line="", kind="external"):
    v = n(id, x, y, w, title, line, kind)
    v.update(height=72, min_title_font_size=18, line_font_size=18, min_line_font_size=17)
    return v


opening("platform-system", "Cisco Secure AI Datacenter platform", [
    o("datacenter", 40, 16, 720, "Cisco Secure AI Datacenter", "Composes fabric, install and GitOps configuration", "author"),
    o("leaves", 240, 112, 480, "Cisco ACI fabric", "Tenant VRFs · SVIs · eBGP L3Outs", "cisco"),
    o("apps", 160, 266, 580, "Management services", "API · Argo CD · OpenShift Virtualization · MCE", "openshift"),
    o("control-planes", 180, 400, 260, "Control-plane pods", "HyperShift", "openshift"),
    o("workers", 460, 400, 260, "KubeVirt worker VMs", "Dual-stack L2Bridge", "openshift"),
    o("isovalent", 160, 514, 580, "Isovalent Enterprise Platform", "Cilium BGP · Tetragon · Hubble Timescape", "cisco"),
    o("storage", 160, 610, 580, "Portworx (swappable CSI)", "Shared RWX block storage", "storage"),
    o("physical", 140, 716, 620, "Cisco UCS servers + disks", "Compute provisions UCS and installs OpenShift"),
], [e((240, 148), (140, 752), "delivery", via=[(70, 148), (70, 752)]),
    e((450, 690), (450, 716), "delivery")],
    [z("openshift", 140, 210, 620, 480, "Management OpenShift cluster"),
     z("tenants", 160, 350, 580, 142, "Hosted tenant OpenShift clusters")], height=808)
