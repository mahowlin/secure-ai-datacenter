# Integrated local render

Run in the Python environment from [README](../README.md). Edit the [shared site inputs](../data/README.md)
and [release](../platform-release.yaml), and render into a fresh output directory.

```bash
scripts/render-all.sh /tmp/datacenter-review
python scripts/validate-gitops-output.py --root /tmp/datacenter-review/repos/secure-ai-gitops
python scripts/verify-artifact-manifest.py --manifest /tmp/datacenter-review/artifact-manifest.yaml \
  --repo secure-ai-gitops --target-root /tmp/datacenter-review/repos/secure-ai-gitops --fail-on-extra
```

The same command renders the Fabric access and tenant L3Out data, UCS and Installer data, and
the GitOps application units. Both the semantic validation and checksum verification are offline.
For the shipped inputs, compare the complete output to [generated/](../generated/).

In the private deployment copy, import the reviewed GitOps files preserving their relative paths.
Bind the site fabric, registry CA, credentials, CSI and controller prerequisites. Proceed one
child at a time using [the manual sync guide](../docs/manual-sync.md).
