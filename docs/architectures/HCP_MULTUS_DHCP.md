# HCP with Multus, DHCP and direct BGP

A hosted worker here is a KubeVirt virtual machine on the management cluster. Its only NIC is a Multus attachment to a Linux bridge on the tenant's worker VLAN (`attachDefaultNetwork: false`), so the guest sits directly on the fabric segment: a dual-stack **L2Bridge**. The NetworkAttachmentDefinition (NAD) names that bridge. The renderer creates the same `cnv-bridge` NAD for the worker NodePool and for the optional DHCP VM, so both land in one broadcast domain. VLANs, bridges and subnets come from the [network catalogue](../../data/networks/example-site.yaml); nothing on the worker chooses them.

Management OpenShift runs the hosted control planes and KubeVirt. Isovalent Enterprise Platform (Cilium) runs two independent BGP control planes toward each tenant VRF: **management Cilium** publishes the hosted API VIP over the tenant's API peering VLAN, and **guest Cilium** on the workers publishes application VIPs over the worker VLAN. The two never share a session or a route table.

[![Hosted control-plane pods stay on management networking; KubeVirt workers join the tenant bridge, lease from the DHCP VM and peer directly with ACI.](../diagrams/nested-cluster-l2bridge.svg)](../diagrams/nested-cluster-l2bridge.svg)

## Building blocks

| Layer | Building blocks in the example | Responsibility |
| --- | --- | --- |
| ACI tenant VRF | Per-tenant VRF, floating SVIs on the API and worker VLANs, eBGP L3Outs (ASN 64530) | Gateway for both address families, router advertisements on the worker VLAN, peering with both Cilium speakers |
| Management host networking (band 30) | `bond1` (eth2 + eth3), per-host `bond1.2401` API addresses, `bond1.2402` → `br-2402` with no host IP | Carries the tenant VLANs to the hosts and bridges the worker VLAN into KubeVirt |
| Management Cilium (band 30, 60) | IsovalentBGPClusterConfig `mgmt-kubeapi-bgp`, ASN 64531, BFD, LB-IPAM pool for the hosted API VIP | Publishes only the hosted control-plane VIP (/32 + /128) to the tenant VRF |
| Hosted control plane (band 60) | HostedCluster `tenant-a`: kube-apiserver, OAuth, Ignition and Konnectivity, all published as Routes | Runs as pods on the management pod network; never joins worker BGP |
| KubeVirt workers (band 60) | NodePool `tenant-a-workers`: two VMs, RWX block root disks, NAD `tenant-a-workers` | Presents the tenant L2 segment to the guest |
| DHCP service (band 30, optional) | VM `worker-dhcp` in `tenant-a-dhcp` running Kea DHCPv4, lease PVC `dhcp-lease-state` | Leases worker IPv4 address, gateway and DNS |
| Guest OpenShift (tenant bands 30, 70) | CLIFE and Cilium, `tenant-a-bgp` (ASN 64532), LB pool `lb-ipam-tenant-a-ingress`, `router-apps-default`, sample app | Owns application Service selection and direct BGP advertisement |

Tenant B repeats every row with VLANs 2411/2412, ASNs 64533/64534 and its own subnets; see the [topology table](../topology.md).

## Address ownership

| Address | Owner | Tenant A example |
| --- | --- | --- |
| Management host API addresses | Per-host NNCP on `bond1.2401` | 192.0.2.70–192.0.2.72/28 and 2001:db8:20:1::6–2001:db8:20:1::8/64 |
| Leaf peers on the API VLAN | ACI floating SVI | 192.0.2.65, 192.0.2.66, 2001:db8:20:1::1 and 2001:db8:20:1::2 |
| Hosted API VIP | Management LB-IPAM pool, advertised by management BGP | 192.0.2.81 and 2001:db8:20:2::81 |
| Worker IPv4 address, gateway, DNS | Kea DHCP on `br-2402` | pool 198.51.100.16–47, router 198.51.100.3, DNS 192.0.2.53 |
| Worker IPv6 address and default route | Leaf router advertisements on VLAN 2402 (SLAAC) | 2001:db8:30:1::/64 |
| Leaf peers on the worker VLAN | ACI floating SVI | 198.51.100.1, 198.51.100.2, 2001:db8:30:1::1 and 2001:db8:30:1::2 |
| Application VIPs | Guest LB-IPAM pool `lb-ipam-tenant-a-ingress` (label `io.cilium/lb-pool: tenant-a-ingress`), advertised by guest BGP | 198.51.100.64/28 and 2001:db8:30:2::/112; `router-apps-default` gets 198.51.100.65 and 2001:db8:30:2::65 |

Exactly one IPv4 authority and one coordinated router-advertisement policy may serve each worker VLAN. If the site already provides DHCP or a relay, skip the DHCP Application and qualify the same lease, renewal and IPv6 checks.

### DHCP lease state

The DHCP VM uses a site-supplied RHEL boot PVC (`dhcp-rhel-boot`) and a separate 2Gi `ReadWriteOnce` block PVC (`dhcp-lease-state`) presented with disk serial `DHCPLEASE`. Argo CD never prunes or deletes the lease claim. The VM is `runStrategy: Manual`, has a static address (198.51.100.10/26) from cloud-init network data, and serves Kea's memfile lease database from `/var/lib/kea`. On initial provisioning only, initialize the confirmed blank lease disk and mount it by filesystem UUID; keep the daemon stopped until the mount and configuration are verified. Preserve the disk on every later boot. The full operator sequence is in the rendered [DHCP README](../../generated/repos/secure-ai-gitops/management-cluster/30-platform-infrastructure/networking/l2bridge/dhcp/README.md).

## Worker boot and control sequence

[![Worker boot ordering from NodePool through bridge NAD, DHCP, Ignition and API to Konnectivity.](../diagrams/hcp-multus-dhcp-boot-control.svg)](../diagrams/hcp-multus-dhcp-boot-control.svg)

1. HyperShift and the KubeVirt provider reconcile the `HostedCluster`, `NodePool`, VM, root disk and worker user data.
2. Multus connects the VM NIC to `br-2402` before QEMU starts.
3. The guest completes DHCPv4 DORA on that segment and receives router advertisements for IPv6.
4. The worker resolves `ignition.tenant-a.example.com`, which points at the hosted API VIP. The VIP is not on the worker subnet, so the packet goes to the leaf gateway. The tenant VRF learned the VIP from management BGP and forwards it over VLAN 2401 to a management host, whose router Service hands it to Ignition.
5. The worker then reaches the hosted kube-apiserver the same way, completes bootstrap and registers as a Node. Tenant band 30 installs CLIFE and Cilium so the Node becomes Ready.
6. Only then does the Konnectivity agent open its outbound mTLS connection. Control-plane requests to the worker use that already-established channel.

Konnectivity does not replace Ignition, DNS, NTP, registry access or general egress.

[![Bootstrap needs a routed path to Ignition, the API and site services; Konnectivity later carries requests over a worker-established channel.](../diagrams/hcp-konnectivity-direction.svg)](../diagrams/hcp-konnectivity-direction.svg)

## Management control-service publication

[![Management Cilium publishes the hosted control endpoints independently of guest worker BGP.](../diagrams/hcp-management-service-bgp.svg)](../diagrams/hcp-management-service-bgp.svg)

The hosted API, OAuth, Ignition and Konnectivity are services of the hosted control plane, but their reachable VIP belongs to the management cluster. The band 60 `CiliumLoadBalancerIPPool` assigns 192.0.2.81/32 and 2001:db8:20:2::81/128 to the router Service, and the `IsovalentBGPAdvertisement` publishes that LoadBalancer IP over the management sessions to both leaves. These sessions never advertise the worker subnet.

## Direct application Service BGP

[![Guest Services, LB-IPAM, Cilium BGP, ACI and backends for direct worker ingress.](../diagrams/hcp-direct-worker-service-bgp.svg)](../diagrams/hcp-direct-worker-service-bgp.svg)

Guest Cilium on every worker peers with both leaves over the worker VLAN, in both address families. The `lb-ipam-tenant-a-ingress` pool gives `router-apps-default` a dual-stack VIP (`externalTrafficPolicy: Local`), and the advertisement publishes it with community 64532:100. ACI imports only permitted prefixes into the tenant VRF. A client in that VRF reaches the VIP through a worker that advertises it; Cilium on that worker selects the backend, and the reply returns the same way. Guest pod traffic between nodes uses VXLAN on the worker VLAN.

## Path ownership summary

| Path | Initiator | First decision | Datapath owner | Failure boundary |
| --- | --- | --- | --- | --- |
| DHCP | Worker guest | Tenant bridge `br-2402` | Kea DHCP VM with retained lease volume | No lease, no usable IPv4 |
| Ignition and API | Worker guest | Default route to the leaf SVI | Tenant VRF → management BGP next hop → router Service → hosted control plane | DNS, route, TLS or Service failure blocks bootstrap |
| Konnectivity | Worker agent (transport); control plane (logical requests) | Worker-established outbound connection | Konnectivity agent and server | No agent, no reverse access |
| Application ingress | Client in the tenant VRF | ACI route to the advertised VIP | Guest Cilium Service and backend selection | No advertisement or healthy backend |
| Egress | Worker or workload | Guest default route to the leaf | Tenant VRF routing | No permitted tenant route |

The management hosts only bridge the worker VLAN; they never route tenant traffic.

## Evidence boundary

This guide explains the declared example composition. It does not claim that any worker, route or service is healthy. Runtime checks belong in the [validation notes](../validations/README.md) and the [manual sync gates](../manual-sync.md).
