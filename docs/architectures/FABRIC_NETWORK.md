# Fabric input handoff

The [network catalogue](../../data/networks/example-site.yaml) is the common source for the management
machine network and each tenant's API and worker VLANs. The Fabric renderer derives VLAN pools and
domains, native management EPG attachment, and separate API and worker interface profiles per tenant.
Each leaf gets one Floating SVI per VLAN. The NAC module renders the leaf's primary IPv4
address from `ip` and inserts the additional IPv6 address as an `l3extIp` child from `ip_shared`.
The physical-domain `floating_ip` is the IPv4 worker gateway supplied by Kea. IPv6 router
advertisements come from the leaf on the same VLAN. Both address families use the
same underlying SVI and source-specific BGP ASN.

Import the reviewed NAC fragments into the site project with its real node IDs, access policies
and existing upstream contracts. The site fabric owner binds the declared physical domain to
the correct ports, enables IPv6 RA on worker link SVIs, and verifies the returned route sets and
both traffic directions. See [Cisco NAC L3Out](https://netascode.cisco.com/docs/data_models/apic/tenants/l3out/)
and [the staging procedure](../../agents/fabric.md).
