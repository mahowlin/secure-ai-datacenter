# Declared Datacenter site inputs

| File | Ownership | Output derived from it |
| --- | --- | --- |
| [clusters/example-management.yaml](clusters/example-management.yaml) | Management name, hardware inventory, NICs and hosted worker replicas | Fabric ownership, UCS names and policies, OpenShift hosts, Argo root and NodePools |
| [networks/example-site.yaml](networks/example-site.yaml) | Management, API peering and worker VLANs in each tenant; both families of subnet, VIP and BGP ASN | NAC-ACI, UCS VLAN lists, Agent network, NMState, Multus, DHCP and BGP |
| [defaults/example.yaml](defaults/example.yaml) | Argo HTTPS repository/ref, DNS, NTP, storage selection and UCS policy references | All three consumers |
| [platform-release.yaml](../platform-release.yaml) | OpenShift 4.22, mirror, Cilium and worked example images | Compute install metadata, mirror policies, OLM and HostedCluster/NodePool releases |

Host positions, leaf peering addresses, the optional DHCP pool and lease server are offsets
into the corresponding subnet. The resolver rejects duplicate VLANs or ASNs, overlapping
address ranges, mismatched IP families and ambiguous allocations before a renderer writes.

Choose appropriately sized site CIDRs and approved image references before deployment.
Keep mirror trust and runtime Secrets out of this public source. See [the integrated sequence](../agents/integrated.md).
