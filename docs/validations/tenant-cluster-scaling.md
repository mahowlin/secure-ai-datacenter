# Tenant scaling acceptance

Change the worker count in [the declared cluster inventory](../../data/clusters/example-management.yaml).
Render, verify the changed NodePool count, and review the worker child diff. Confirm address pool
capacity, storage provisioning and pod network capacity before syncing. After sync, verify that
the expected number of machines and guest Kubernetes nodes become Ready with IPv4 and IPv6.
Check that application sessions recover on both paths and confirm the set of actual advertised
next hops on the fabric. Record review SHA and actual observations.
