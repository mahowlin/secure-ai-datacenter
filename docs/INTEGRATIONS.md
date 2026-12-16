# Integration ownership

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
