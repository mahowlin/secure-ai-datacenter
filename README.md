# Cisco Secure AI Datacenter

Compose a dual-stack OpenShift 4.22 management cluster and two hosted clusters from one set of declared inputs. The local renderer emits Cisco ACI Fabric configuration, Cisco UCS and OpenShift Compute inputs, and seven-band Argo CD GitOps resources for the same site.

![Datacenter, Fabric, Compute, GitOps and Airgap handoffs](docs/diagrams/repository-handoffs.svg)

## Render the example

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
scripts/render-all.sh /tmp/datacenter-review
python -m unittest discover -s tests -v
```

[Site inputs](data/README.md) define the management cluster, worker counts, VLANs, addressing and BGP ASNs. [Release inputs](platform-release.yaml) select OpenShift 4.22, the mirror and each sample image. The compact example uses documentation-only IPv4 and IPv6 addresses. Before deployment, replace them with site allocations sized for the desired pods and services and qualify the exact release and images.

| Consumer | Generated handoff | How to use it |
| --- | --- | --- |
| Fabric | [secure-ai-fabric/data](generated/repos/secure-ai-fabric/data/) | Review access domains, the management network and both tenant L3Outs in the site's NAC project. |
| Compute | [secure-ai-compute/data](generated/repos/secure-ai-compute/data/) | Review UCS policy and Agent-based OpenShift inputs. Prepare the vendor Cilium Day 1 package and bind runtime inputs before ISO creation. |
| GitOps | [secure-ai-gitops](generated/repos/secure-ai-gitops/) | Preserve the seven-band paths and follow [manual GitLab and Argo CD sync](docs/manual-sync.md). |

The GitOps CLI resolves the same local site as Fabric and Compute. It emits 31 manual Argo CD child Applications, with plain Kubernetes/OpenShift resources in each child directory. The single bootstrap Kustomization enrolls the platform operator child initially. See the [topology and acceptance checks](docs/topology.md), [repo map](repo-map.yaml) and [artifact manifest](generated/artifact-manifest.yaml).

This repository provides source and review artifacts. Fabric approval, site image and credential preparation, and validation in the deployment repositories are separate operator responsibilities. The [standalone example](examples/standalone/) uses the same Compute input shape.

See [LICENSE](LICENSE) for the Cisco Sample Code License.
