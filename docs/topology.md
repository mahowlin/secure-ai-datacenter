# Dual-stack L2Bridge topology

![Management and tenant API ownership and traffic paths](diagrams/network-contract.svg)

The management routers publish the hosted API, OAuth, Ignition and Konnectivity Routes through a tenant-specific VIP. The workers cross the fabric to reach that VIP. Guest Cilium peers directly with the corresponding fabric VRF and advertises the guest application VIPs. Keep API and app VIP ranges separate. IPv4 DHCP serves the worker links. The site's router advertisements supply IPv6 SLAAC and the IPv6 default route. Supply IPv4 DNS through DHCP and qualify IPv6 RDNSS if used. Ensure one authorized DHCP authority and one coordinated IPv6 router-advertisement policy per worker VLAN.

| Binding | Tenant A | Tenant B |
| --- | --- | --- |
| Management API VLAN / SVI network | 2401 / 192.0.2.64/28, 2001:db8:20:1::/64 | 2411 / 192.0.2.112/28, 2001:db8:21:1::/64 |
| API VIP | 192.0.2.81, 2001:db8:20:2::81 | 192.0.2.97, 2001:db8:21:2::81 |
| Worker VLAN and link | 2402 / 198.51.100.0/26, 2001:db8:30:1::/64 | 2412 / 198.51.100.128/26, 2001:db8:31:1::/64 |
| Worker gateway | 198.51.100.3 and site IPv6 RA router | 198.51.100.131 and site IPv6 RA router |
| Guest application VIP | 198.51.100.65, 2001:db8:30:2::65 | 198.51.100.193, 2001:db8:31:2::65 |
| Fabric / management / worker ASN | 64530 / 64531 / 64532 | 64530 / 64533 / 64534 |
| Guest pod CIDRs | 203.0.113.64/26 and 2001:db8:100::/56 | 203.0.113.192/26 and 2001:db8:200::/56 |
| Guest Service CIDRs | 203.0.113.128/26 and 2001:db8:110::/112 | 203.0.113.0/26 and 2001:db8:210::/112 |

Before a real rollout, supply appropriately sized, non-overlapping pod, Service, worker, VIP and transit ranges. Set management inventory labels and bond NIC names to match the site. Configure redundant fabric peers, route budgets and per-AFI import/export policy. Enforce neighbor authentication where supported. Advertise only approved VIP routes toward each tenant. Check both the forward and return path before adding a second tenant.

Bring the management CNI up using the site-qualified installation path before Layer 30. On each guest, use the matching vendor CLIFE package and reconcile the same pod and Service networks in HostedCluster, the guest Network and CiliumConfig. Inspect released CRDs for the exact MCE and Cilium pair.

The [L2Bridge guide](architectures/HCP_MULTUS_DHCP.md) follows one worker through DHCP, boot and both BGP domains in detail.

## Worker to hosted API packet path

From a tenant worker, resolve the hosted API A and AAAA records. The guest sends the
packet over its Multus worker NIC. The Linux bridge and bond on the management host
forward Layer 2 frames to the correct ACI leaf. ACI routes inside that tenant's VRF
to a management speaker advertising the hosted API VIP. The management router
Service sends the request to the hosted control-plane pods. The return goes through
ACI back to the worker VLAN. Verify both IP families and the reverse route before
joining workers.

For an application packet, the tenant VRF routes the app VIP directly to a tenant
worker speaker. Cilium handles Service backend selection on the tenant worker
datapath. This flow uses the worker VLAN and tenant policy, separate from the
hosted API route.

## Release references

- [OpenShift hosted control planes networking](https://docs.redhat.com/en/documentation/openshift_container_platform/4.22/html/hosted_control_planes/hcp-networking)
- [OpenShift hosted control planes overview and supported environments](https://docs.redhat.com/en/documentation/openshift_container_platform/4.22/html/hosted_control_planes/hcp-overview)
- [Portworx Enterprise StorageCluster contract](https://docs.portworx.com/portworx-enterprise/reference/crd/storage-cluster)
