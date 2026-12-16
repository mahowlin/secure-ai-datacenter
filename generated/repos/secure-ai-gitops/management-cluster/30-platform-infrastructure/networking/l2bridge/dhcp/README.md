# Optional KubeVirt DHCP

These optional Applications run a vendor Kea DHCPv4 package inside a stock RHEL VM on each worker VLAN. The configured tenants ([tenant-a](tenant-a/), [tenant-b](tenant-b/)) each have a Namespace, NAD, VM, Kea ConfigMap and separate lease PVC. The VM uses a site-supplied boot PVC and is manual-start. Use existing DHCP or relay if the site already supplies IPv4. Choose one IPv4 authority per VLAN. The fabric supplies IPv6 SLAAC in both cases.

1. Sync the tenant's underlay. Confirm the worker bridge, DHCP broadcast domain and IPv6 RA.
2. Sync the DHCP Application. Import a supported RHEL guest disk into dhcp-rhel-boot in the same namespace using CDI and approved local media. Deliver dhcp-cloud-init from the private credential workflow, with a restricted operator login and no embedded passwords. Provide the vendor Kea package from the site's RPM mirror.
3. Confirm both PVCs bind, then start the VM with virtctl. In an approved guest console, identify the lease disk by serial DHCPLEASE. On **initial provisioning only**, initialize the confirmed blank lease disk and mount it persistently at /var/lib/kea using its filesystem UUID and the package service's expected ownership and SELinux labeling. Keep the daemon stopped until the mount and config are verified. Preserve the existing disk and filesystem on subsequent boots.
4. Copy the Kea configuration to /etc/kea/kea-dhcp4.conf via the approved management channel. Validate with kea-dhcp4 -t /etc/kea/kea-dhcp4.conf. Scope guest firewall ingress to DHCPv4 on the worker NIC. Configure a systemd RequiresMountsFor=/var/lib/kea override on kea-dhcp4 before starting the service. Check the systemd unit and lease file after a client obtains and renews its lease.
5. Verify the worker gets its address, gateway and DNS, and separately confirm its IPv6 address and default route. Verify lease retention after a planned service restart before accepting the DHCP path.

~~~bash
: "${DHCP_NS:?Set the selected tenant DHCP namespace}"
oc --context "$MGMT" -n "$DHCP_NS" get pvc,vm
oc --context "$MGMT" -n "$DHCP_NS" get configmap kea-dhcp4 -o json | jq -r '.data["kea-dhcp4.conf"]'
virtctl --context "$MGMT" -n "$DHCP_NS" start worker-dhcp
oc --context "$MGMT" -n "$DHCP_NS" wait vmi/worker-dhcp --for=condition=Ready --timeout=10m
~~~

For external DHCP, skip these Applications and qualify the same allocation, renewal and IPv6 checks before worker sync.
