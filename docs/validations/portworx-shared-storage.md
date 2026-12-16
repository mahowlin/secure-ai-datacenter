# Hosted-worker storage acceptance

Install the site-qualified CSI operator and confirm its controller and storage nodes are ready.
Apply a sample claim to verify the configured guest boot storage class supports RWX Block.
Confirm the expected PVCs, StorageProfile and KubeVirt VM startup. When using the optional DHCP VM,
confirm the site's lease disk supports RWO Block, check retention across a controlled VM restart
and keep the same persistent claim. Choose one IPv4 DHCP authority.

The [Portworx storage sample](../../generated/repos/secure-ai-gitops/management-cluster/30-platform-infrastructure/storage/README.md)
is swappable. Substitute the corresponding site storage class and check its effective access
and volume modes before enrolling worker objects.
