# Multus worker network acceptance

1. Confirm the management node NNCP has the VLAN and bridge, with both IP stacks disabled on
   the worker bridge itself. Inspect the NAD in the generated HostedControlPlane namespace.
2. Check the guest has an IPv4 lease and an IPv6 global address and default route. Confirm
   there is one active IPv4 allocation authority and the intended fabric RA on that VLAN.
3. Check both peer families from the guest. The tenant's route to its hosted API must traverse
   the fabric and reach the management Service VIP. Inspect the reverse path from management
   through the tenant VRF to the guest prefix.
4. Check HTTPS to the tenant application over both families. Verify the advertised app VIP
   and Service endpoints on the actual workers. Record source, destination, peer, and result.
