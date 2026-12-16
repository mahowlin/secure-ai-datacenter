# Datacenter agent entry point

Use the shared declared site inputs and preserve the Fabric, Compute and native GitOps handoffs described in [README](README.md) and [repo-map.yaml](repo-map.yaml). Keep site-specific credentials and release receipts in their private owner repositories.

| Task | Authoritative input | Procedure |
| --- | --- | --- |
| Change site topology or replica counts | [Site data](data/README.md), [release](platform-release.yaml) | [Integrated render](agents/integrated.md) |
| Review ACI and UCS transport | Network catalogue, parent inventory | [Fabric](agents/fabric.md), [installation](agents/installation.md) |
| Deploy the hosted example | Seven-band GitOps artifacts | [Manual Argo CD sync](docs/manual-sync.md) |
| Validate custody and source safety | Staged index and generated checksums | [Artifact verification](agents/generated-artifacts.md) |

Use the Python environment from README. Rerender into an empty review directory. Keep generated output mechanically derived and run the changed-input suite. Local verification does not execute the destination pipelines, APIC changes, ISO boot or cluster sync.
