# Image delivery: vendor sources, site registry and consumers

Image delivery crosses one hard bootstrap boundary: OpenShift needs its images before it exists. The example therefore pulls everything, from the first install to the hosted workers, from one site registry (`mirror.example.com:5000`) that is mirrored and trusted before the management cluster boots.

[![Vendor sources feed the site registry before bootstrap; the Agent install, management cluster, hosted control planes and hosted worker VMs each pull from it with their own mirror mapping and trust.](../diagrams/registry-chain.svg)](../diagrams/registry-chain.svg)

For a connected installation, reachable vendor services may replace the site registry. A selected site registry must be available, populated and trusted before installation.

## Each stage has an owner

| Stage | Configuration owner | What the example renders |
| --- | --- | --- |
| Release and mirror selection | Datacenter [platform-release.yaml](../../platform-release.yaml) | OpenShift 4.22 release tag, mirror host, operator index, Cilium version, Timescape tag, and CLIFE, ClickHouse and sample image digests |
| Vendor sources → site registry | [Airgap](https://github.com/mahowlin/secure-ai-airgap) or the site's existing mirror process | Mirrored content by digest and the registry CA (site-owned, not rendered here) |
| First boot | Compute [install-config.yaml](../../generated/repos/secure-ai-compute/data/openshift/example-management/install-config.yaml) and [metadata.yaml](../../generated/repos/secure-ai-compute/data/openshift/example-management/metadata.yaml) | `imageDigestSources` in install-config; mirrored `releaseImage` in metadata; additional trust added privately |
| Management cluster | GitOps band 10 and band 20 | [CatalogSource](../../generated/repos/secure-ai-gitops/management-cluster/10-operators/install/catalogsource-redhat-operators-local.yaml) for the mirrored operator index, [ImageDigestMirrorSet](../../generated/repos/secure-ai-gitops/management-cluster/20-openshift-platform/node-config/image-digest-mirror-set.yaml) with `NeverContactSource` |
| Hosted control planes and workers | GitOps band 60 [HostedCluster](../../generated/repos/secure-ai-gitops/management-cluster/60-hosted-clusters/tenant-a/control-plane/hostedcluster.yaml) | `imageContentSources` for OpenShift and Isovalent images, `additionalTrustBundle: registry-ca-bundle`, site pull Secret; HostedCluster and NodePool release images pull directly from the site registry |
| Hosted worker VMs | NodePool release image plus the HostedCluster mirror mapping | Pulls leave the worker through its default route to the leaf and the tenant VRF to the site registry |

## Keep the boundaries intact

- Edit registry and release facts once, in Datacenter, and regenerate every consumer. Do not patch generated mirror lists.
- The registry CA goes into the management cluster's `image.config.openshift.io/cluster` additional trust bundle and into a `registry-ca-bundle` ConfigMap in each hosted-cluster namespace. Neither is in this public source; see the rendered [registry and trust notes](../../generated/repos/secure-ai-gitops/management-cluster/30-platform-infrastructure/registry/README.md).
- Each tenant VRF needs a route to the site registry for its worker VLAN. Hosted control-plane pods pull over the management network; worker VMs pull over the tenant fabric. Verify both.
- A ready CatalogSource or an applied IDMS does not prove image contents or credentials. Prove a mirrored pull by digest, without a public fallback, on the management nodes and on a hosted worker.

## Configuration and artifact owners

Datacenter selects versions and mirror policy. Airgap or the site prepares and verifies registry content. Compute and GitOps consume the rendered mirror mappings; private credentials and CA material stay with each execution owner. The [artifact procedure](../../agents/generated-artifacts.md) covers checksums and transport.
