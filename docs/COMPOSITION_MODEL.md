# Composition model

[The resolver](../scripts/resolver.py) joins the cluster inventory, network catalogue,
platform release and site defaults into a typed site. Fabric consumes link peering
and access intent. Compute consumes management networking and hardware. GitOps
consumes the tenant worker networks, API peering fields, desired worker counts and
platform release directly.

## GitOps ownership

The renderer produces one Application unit for each phase. An Application unit
pairs its typed destination with explicit Kubernetes objects. The renderer writes
the objects directly in their numbered band. Shared vendor resources come from
the [component declarations](../templates/gitops/) and receive site or release values
at render time. The Application source points to the exact resulting folder.

| Root | Content |
| --- | --- |
| `00-argocd-bootstrap/` | Root Application, manual child definitions and one bootstrap Kustomization |
| `management-cluster/` | 10 operators, 20 OpenShift platform, 30 shared infrastructure, 40 runtime security, 50 observability, 60 hosted lifecycle |
| `tenant-clusters/` | Per-tenant networking and 70 user applications |
| `sealed-secrets/` | Optional controller namespace and site binding instructions |

## Trace a change

Edit a worker VLAN, worker IPv6 subnet and replica count in [data](../data/README.md).
The new VLAN appears in NAC-ACI and UCS, the NNCP and the Multus bridge config. The
new subnet changes ACI's peer addresses and the guest BGP peer definitions while the
NodePool receives the configured replica count. The Compute management addresses
change when the management network changes. [The integration tests](../tests/test_native_composition.py)
exercise all of these edits through the command-line renderers.

[Offline verification](../agents/generated-artifacts.md) establishes the generated
model and exact ownership. [Manual rollout](manual-sync.md) establishes the site's
actual readiness and path behavior.
