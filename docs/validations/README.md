# Validation

Local tests load real input YAML, run all four CLI renderers, check the exact field changes and
assert that malformed wiring, altered replicas and conflicting VLANs fail. Local checks also
verify the complete artifact inventory, staged source and manual bootstrap assembly.

Runtime acceptance requires qualified vendor releases, approved Fabric and Compute plans, and
the intended management and guest clusters. Check [Multus and BGP paths](multus-worker-scenarios.md),
[storage](portworx-shared-storage.md) and [tenant scaling](tenant-cluster-scaling.md) before advancing
each applicable [manual sync step](../manual-sync.md).
