# Diagram sources and owners

Each diagram is drawn by the Python file beside the SVG, using the shared `diagram_theme.py`. Network values in `platform-views.py` are read from the [site inputs](../../data/README.md); the other generators state the example values in their labels. The owning page is where each picture is explained.

| Source / render | Owning page | What it shows |
| --- | --- | --- |
| `platform-views.py` / [platform-system.svg](platform-system.svg) | [README](../../README.md) | Platform overview: ACI, UCS, management OpenShift, hosted clusters, Isovalent Enterprise Platform and storage |
| `repository-handoffs.py` / [repository-handoffs.svg](repository-handoffs.svg) | [README](../../README.md) | Site inputs fan out into Fabric, Compute and seven-band GitOps handoffs |
| `platform-views.py` / [platform-integration.svg](platform-integration.svg) | [Integration ownership](../INTEGRATIONS.md) | Fabric, bonds, BGP, HyperShift, KubeVirt, storage and GitOps on one compact cluster |
| `platform-views.py` / [network-contract.svg](network-contract.svg) | [Topology](../topology.md) | Management access versus tenant peering, bonds, VLANs and ASNs |
| `platform-views.py` / [install-lifecycle.svg](install-lifecycle.svg) | [Compact bare-metal install](../architectures/COMPACT_BAREMETAL_INSTALL.md) | Site services and inputs → Agent ISO → boot → OpenShift → GitOps |
| `platform-views.py` / [registry-chain.svg](registry-chain.svg) | [Image-delivery chain](../architectures/REGISTRY_CHAIN.md) | Vendor sources, site registry and each image consumer |
| `composition-flow.py` / [composition-flow.svg](composition-flow.svg) | [Composition model](../COMPOSITION_MODEL.md) | Inputs → resolved site → four parallel renderers and their destinations |
| `management-tenant-architecture.py` / [management-tenant-architecture.svg](management-tenant-architecture.svg) | [Composition model](../COMPOSITION_MODEL.md) | Management bands that exist before a tenant is created |
| `hosted-tenant-realization.py` / [hosted-tenant-realization.svg](hosted-tenant-realization.svg) | [Composition model](../COMPOSITION_MODEL.md) | Control-plane pods, KubeVirt workers and the guest boundary of one tenant |
| `nested-cluster-l2bridge.py` / [nested-cluster-l2bridge.svg](nested-cluster-l2bridge.svg) | [HCP with Multus, DHCP and direct BGP](../architectures/HCP_MULTUS_DHCP.md) | Control-plane pods, bridged workers, the DHCP VM and direct worker BGP |
| `hcp-multus-dhcp-boot-control.py` / [hcp-multus-dhcp-boot-control.svg](hcp-multus-dhcp-boot-control.svg) | [HCP with Multus, DHCP and direct BGP](../architectures/HCP_MULTUS_DHCP.md) | Bridge NAD, DHCP, Ignition and API dependencies before worker readiness |
| `hcp-konnectivity-direction.py` / [hcp-konnectivity-direction.svg](hcp-konnectivity-direction.svg) | [HCP with Multus, DHCP and direct BGP](../architectures/HCP_MULTUS_DHCP.md) | Bootstrap paths through the tenant VRF, then the worker-established Konnectivity channel |
| `hcp-management-service-bgp.py` / [hcp-management-service-bgp.svg](hcp-management-service-bgp.svg) | [HCP with Multus, DHCP and direct BGP](../architectures/HCP_MULTUS_DHCP.md) | Management Cilium publishes the hosted control endpoints |
| `hcp-direct-worker-service-bgp.py` / [hcp-direct-worker-service-bgp.svg](hcp-direct-worker-service-bgp.svg) | [HCP with Multus, DHCP and direct BGP](../architectures/HCP_MULTUS_DHCP.md) | Guest Services, LB-IPAM, Cilium BGP and ACI for application ingress |
| `observability-integrations.py` / [observability-integrations.svg](observability-integrations.svg) | [Integration ownership](../INTEGRATIONS.md#observability-and-runtime-security) | Tetragon, Hubble Timescape Lite and monitoring on the management cluster |

Regenerate from this directory with the repository Python environment:

```bash
cd docs/diagrams
for f in *.py; do [ "$f" = diagram_theme.py ] || python "$f"; done
```

Review each SVG at normal Markdown width: labels readable, endpoints correct, few crossings, and every value matching the site inputs.
