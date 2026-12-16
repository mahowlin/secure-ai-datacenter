# Integration ownership

[![Cisco ACI, the management and tenant bonds, Isovalent Enterprise Platform (Cilium) BGP, HyperShift, KubeVirt, Portworx and Argo CD on a compact bare-metal OpenShift cluster.](diagrams/platform-integration.svg)](diagrams/platform-integration.svg)

| Layer | Owns | Handoff |
| --- | --- | --- |
| Cisco ACI Fabric | Physical uplinks, isolated tenant VRFs, API and worker SVIs and eBGP | [Fabric guide](../agents/fabric.md) |
| UCS and OpenShift Compute | Hardware connectivity, management addresses, release and CNI bootstrap | [Installation guide](../agents/installation.md) |
| Airgap and registry | Mirror content and trust, availability and needed entitlement | [Registry integration notes](../generated/repos/secure-ai-gitops/management-cluster/30-platform-infrastructure/registry/README.md) |
| Management GitOps | Operators, NMState, CSI, hosted control-plane pods, NodePools and tenant bridges | [Manual sync](manual-sync.md) |
| Tenant GitOps | Workload Cilium, direct worker eBGP, tenant service VIPs, ingress and sample apps | [Topology](topology.md) |

The two BGP control planes exchange different prefixes with the tenant VRF. The management
path publishes the hosted API and control endpoints. The tenant workers publish their
application VIPs. Worker traffic to the hosted API traverses ACI and returns through the
management service path. Application packets traverse the tenant VRF and worker datapath.

## Observability and runtime security

Bands 40 and 50 are optional on the management cluster. Tetragon is band 40; Timescape Lite and monitoring are band 50. Hubble Timescape Lite imports Cilium
identities, nodes and policies through its Kubernetes importer and exposes push and stream
APIs for a site-configured Hubble flow export. Tetragon applies an example TracingPolicy.
Hosted tenants are separate Kubernetes APIs; add their observability per tenant.

[![Management Cilium and optional Tetragon feed Hubble Timescape Lite and OpenShift user workload monitoring; hosted tenants stay behind their own API boundary.](diagrams/observability-integrations.svg)](diagrams/observability-integrations.svg)

| Component | Band | Rendered resources |
| --- | --- | --- |
| Tetragon | 40 | [TracingPolicy](../generated/repos/secure-ai-gitops/management-cluster/40-runtime-security/tetragon/observe-open.yaml) |
| Hubble Timescape Lite | 50 | [StatefulSet with ephemeral ClickHouse (emptyDir)](../generated/repos/secure-ai-gitops/management-cluster/50-observability/timescape/statefulset-hubble-timescape-lite.yaml), [export Service](../generated/repos/secure-ai-gitops/management-cluster/50-observability/timescape/service-hubble-timescape-export.yaml), [network policy](../generated/repos/secure-ai-gitops/management-cluster/50-observability/timescape/network-policy.yaml) |
| OpenShift monitoring | 50 | [User workload monitoring](../generated/repos/secure-ai-gitops/management-cluster/50-observability/monitoring/cluster-monitoring.yaml) |
