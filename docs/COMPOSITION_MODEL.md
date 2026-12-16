# Composition model

[![Cluster inventory, networks, defaults and release are combined and validated once, then rendered in parallel for ACI, UCS, OpenShift installation and seven-band GitOps.](diagrams/composition-flow.svg)](diagrams/composition-flow.svg)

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

## Management and hosted tenant constructs

The management cluster is prepared band by band before any tenant exists. Bands 10 and 30
install the virtualization, hosted-control-plane and network APIs that a HostedCluster needs.

[![Argo CD, OpenShift Virtualization, multicluster engine and the band 30 network platform provide the APIs that the band 60 tenant lifecycle requires.](diagrams/management-tenant-architecture.svg)](diagrams/management-tenant-architecture.svg)

Each hosted tenant is then a HostedCluster and NodePool in band 60. HyperShift creates the
control-plane pods; OpenShift Virtualization creates the worker VMs on the tenant bridge.
Their API and Nodes form the guest cluster, which Argo CD reconciles from `tenant-clusters/`.

[![The tenant inputs render a HostedCluster and NodePool; HyperShift and KubeVirt realize control-plane pods and worker VMs that together form the guest cluster.](diagrams/hosted-tenant-realization.svg)](diagrams/hosted-tenant-realization.svg)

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
