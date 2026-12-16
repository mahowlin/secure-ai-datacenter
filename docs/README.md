# Datacenter documentation

Start with the [dual-stack topology](topology.md) for the whole picture, then follow one hosted worker from its VLAN to its Service advertisement in the [L2Bridge guide](architectures/HCP_MULTUS_DHCP.md). The [composition model](COMPOSITION_MODEL.md) shows how one set of inputs becomes Fabric, Compute and GitOps files. The [manual sync guide](manual-sync.md) is the deployment procedure.

## Platform guide

| Title | Purpose |
| --- | --- |
| [Dual-stack topology](topology.md) | Per-tenant VLANs, subnets, VIPs and ASNs, and the worker-to-API and application packet paths. |
| [HCP with Multus, DHCP and direct BGP](architectures/HCP_MULTUS_DHCP.md) | How a KubeVirt worker joins the tenant bridge, gets its addresses, boots and advertises Services. |
| [Compact bare-metal install](architectures/COMPACT_BAREMETAL_INSTALL.md) | Install the three-node management cluster with Isovalent Enterprise Platform (Cilium) as the CNI from first boot; the single-node variant. |
| [Fabric input handoff](architectures/FABRIC_NETWORK.md) | Management EPG, per-tenant interface profiles, floating SVIs and dual-stack eBGP. |
| [Site input fields](architectures/INSTALL_INPUT_REFERENCE.md) | Editable fields, derived values and private runtime boundaries. |
| [Image-delivery chain](architectures/REGISTRY_CHAIN.md) | Vendor sources, the site registry and how management and hosted clusters trust and pull from it. |
| [Composition model](COMPOSITION_MODEL.md) | Inputs to resolved site to four renderers; management and hosted tenant constructs. |
| [Integration ownership](INTEGRATIONS.md) | Where fabric, compute, management GitOps, tenant GitOps and observability meet. |
| [Manual GitLab and Argo CD sync](manual-sync.md) | Promote one child Application at a time, with the readiness check for each band. |
| [Diagram index](diagrams/README.md) | Which generator draws each diagram and which page explains it. |

## Focused validation

These pages say what a check has to observe. They are not a log of a run.

| Workstream | Purpose |
| --- | --- |
| [Validation overview](validations/README.md) | Offline tests versus runtime acceptance. |
| [Multus worker scenarios](validations/multus-worker-scenarios.md) | What each worker networking and BGP scenario has to show. |
| [Shared storage](validations/portworx-shared-storage.md) | Why worker disks use RWX block volumes and what to check. |
| [Tenant scaling](validations/tenant-cluster-scaling.md) | Sizing direct worker BGP as tenants and workers grow. |
