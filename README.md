# Cisco Secure AI Datacenter

**Declared site inputs → validate and render → reviewed configuration for every layer.** One set of YAML describes a dual-stack OpenShift 4.22 management cluster on three bare-metal servers and two hosted OpenShift clusters whose workers are KubeVirt VMs. The local renderers emit Cisco ACI Fabric data, Cisco UCS and Agent-based OpenShift inputs, and a seven-band Argo CD GitOps tree for the same site.

Each hosted cluster gets its own ACI VRF, API peering VLAN and worker VLAN. Worker VMs attach directly to a Linux bridge on the tenant VLAN (dual-stack L2Bridge), lease IPv4 from an optional KubeVirt DHCP VM and take IPv6 from fabric router advertisements. Isovalent Enterprise Platform runs two separate BGP control planes: management Cilium publishes each hosted API VIP, and guest Cilium on the workers publishes the tenant's application VIPs.

[![Cisco Secure AI Datacenter composes ACI, UCS/OpenShift install and GitOps configuration. A compact management OpenShift cluster hosts HyperShift control-plane pods and KubeVirt worker VMs on Isovalent Enterprise Platform networking and shared Portworx storage.](docs/diagrams/platform-system.svg)](docs/diagrams/platform-system.svg)

## Start here

| What you want to do | Where to start |
| --- | --- |
| See the whole platform and its packet paths | [Dual-stack topology](docs/topology.md) and [HCP with Multus, DHCP and direct BGP](docs/architectures/HCP_MULTUS_DHCP.md) |
| Change sites, VLANs, addresses or worker counts | [Site inputs](data/README.md) and the [composition model](docs/COMPOSITION_MODEL.md#trace-a-change) |
| Install the management cluster | [Compact bare-metal install](docs/architectures/COMPACT_BAREMETAL_INSTALL.md) |
| Prepare images and registry trust | [Image-delivery chain](docs/architectures/REGISTRY_CHAIN.md) |
| Deploy the hosted clusters band by band | [Manual GitLab and Argo CD sync](docs/manual-sync.md) |
| Find every guide and diagram | [Documentation index](docs/README.md) |

## Technology vendors and projects

Exact versions come from [platform-release.yaml](platform-release.yaml); enabled components come from the [site inputs](data/README.md).

| Vendor | Technology and role |
| --- | --- |
| **Cisco** | UCS servers and Intersight policies; ACI fabric with per-tenant VRFs, floating SVIs and eBGP L3Outs, automated through APIC |
| **Red Hat** | OpenShift Container Platform 4.22, OpenShift Virtualization (KubeVirt), multicluster engine with HyperShift hosted control planes, NMState and OpenShift GitOps (Argo CD) |
| **Isovalent (Cisco)** | Isovalent Enterprise Platform: Cilium CNI, Enterprise BGP Control Plane with BFD, LB-IPAM, Tetragon runtime security and Hubble Timescape |
| **Pure Storage / Portworx** | Example CSI for RWX block worker disks and DHCP lease volumes; any CSI with equivalent StorageProfile behavior can replace it |

Upstream building blocks include **HyperShift**, **KubeVirt**, **Multus**, **Argo CD**, **Cilium** and the **NAC-ACI** data model from netascode. The optional worker DHCP service runs a vendor **Kea** DHCPv4 package inside a RHEL VM.

## Configure, render and review

[![Site inputs fan out through local renderers into Fabric, Compute and seven-band GitOps handoffs; Airgap supplies mirrored content and trust.](docs/diagrams/repository-handoffs.svg)](docs/diagrams/repository-handoffs.svg)

### 1. Configure the site

| Input | Controls |
| --- | --- |
| [Cluster inventory](data/clusters/example-management.yaml) | Three hosts, NIC MACs, boot disks, management and tenant bonds, hosted worker replicas |
| [Network catalogue](data/networks/example-site.yaml) | Fabric ASN and leaves; management network; per-tenant API and worker VLANs, dual-stack subnets, VIPs, DHCP range and ASNs |
| [Site defaults](data/defaults/example.yaml) | Base domain, DNS, NTP, Argo CD repository, storage class and worker VM size, UCS policy names |
| [Release](platform-release.yaml) | OpenShift version and mirror, Cilium, CLIFE, Timescape and sample images |

The example uses documentation-only addresses (192.0.2.0/24, 198.51.100.0/24, 203.0.113.0/24, 2001:db8::/32) and private ASNs 64530–64534. The resolver rejects duplicate VLANs or ASNs, overlapping ranges, mixed address families and ambiguous allocations before any renderer writes. Replace every value with site allocations before deployment.

### 2. Render

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
out="$(mktemp -d)/review"   # render-all.sh refuses an existing directory
scripts/render-all.sh "$out"
python -m unittest discover -s tests -v
```

`render-all.sh` writes only into a new output directory and validates the inputs, runs the four renderers, checks the GitOps semantics and writes an artifact manifest. The [integrated sequence](agents/integrated.md) adds checksum verification. For the shipped inputs, the result matches [generated/](generated/) exactly.

### 3. Review and hand off

The generated tree mirrors each destination repository. Remove the `generated/repos/<repository>/` prefix and keep the rest of the path.

| Consumer | Generated handoff | Review |
| --- | --- | --- |
| Fabric | [access.yml](generated/repos/secure-ai-fabric/data/example-management/access.yml), [management.yml](generated/repos/secure-ai-fabric/data/example-management/management.yml), [tenants.yml](generated/repos/secure-ai-fabric/data/example-management/tenants.yml) | Access domains, management EPG, tenant VRFs, SVIs and L3Outs in the site's NAC project. [Fabric guide](docs/architectures/FABRIC_NETWORK.md) |
| Compute | [install-config.yaml](generated/repos/secure-ai-compute/data/openshift/example-management/install-config.yaml), [agent-config.yaml](generated/repos/secure-ai-compute/data/openshift/example-management/agent-config.yaml), [UCS policies](generated/repos/secure-ai-compute/data/ucs/) | Dual-stack agent interfaces, MAC and disk hints, UCS VLANs. Add the vendor CLIFE Day 1 bundle privately. [Installation guide](agents/installation.md) |
| GitOps | [root Application](generated/repos/secure-ai-gitops/00-argocd-bootstrap/root-application.yaml), [management bands](generated/repos/secure-ai-gitops/management-cluster/), [tenant bands](generated/repos/secure-ai-gitops/tenant-clusters/) | 31 manual child Applications with plain Kubernetes resources in each band folder. [Manual sync](docs/manual-sync.md) |

The [artifact manifest](generated/artifact-manifest.yaml) records ownership and checksums; the [repo map](repo-map.yaml) names each consumer. The [standalone example](examples/standalone/) renders a single-node OpenShift install from the same input shape.

## Seven GitOps bands

| Band | Management cluster | Each hosted tenant cluster |
| --- | --- | --- |
| 00 (bootstrap) | Root Application and manual child list | Tenant child Applications are defined here too |
| 10 | Operators and operands: GitOps, NMState, OpenShift Virtualization, MCE | — |
| 20 | Image mirrors, cert-manager, credential inputs | — |
| 30 | Tenant bond, API VLANs, worker bridges, management BGP, Portworx CSI, optional DHCP | CLIFE, Cilium, worker BGP, ingress VIP |
| 40 | Optional Tetragon | — |
| 50 | Optional monitoring and Hubble Timescape Lite | — |
| 60 | HostedCluster, NodePool and worker NAD | — |
| 70 | — | Sample application and TLS Route |

Band 00 is the bootstrap: the root Application and the list of manual child Applications. Bands 10–70 are the seven numbered GitOps bands. The optional top-level [sealed-secrets/](generated/repos/secure-ai-gitops/sealed-secrets/) folder holds the Sealed Secrets controller namespace and site binding notes; its `sealed-secrets-example` child is one of the 31 Applications.

## Scope and license

This repository provides source and review artifacts. Fabric approval, image and credential preparation, ISO boot and cluster sync are operator responsibilities in the deployment repositories. Successful rendering does not qualify a release; check the exact OpenShift, MCE and Isovalent Enterprise Platform tuple against the vendor support matrices.

See [LICENSE](LICENSE) for the Cisco Sample Code License. Product software, entitlement and vendor support remain separate from this reference code.
