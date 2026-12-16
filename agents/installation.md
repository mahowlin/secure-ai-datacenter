# Prepare Compute inputs for installation

Read the selected [release](../platform-release.yaml) and [site hardware and address inventory](../data/README.md).
The example metadata names OpenShift 4.22.0 and uses a site-approved 4.22 mirror tag. Qualify the exact
release digest in the private environment and set `openshift.releaseDigest` in the release input. Publish matching
OLM catalog and image content, DNS records for both address families, and registry trust.

```bash
python scripts/render-ocp.py --output /tmp/ocp-review
python scripts/render-ucs.py --output /tmp/ucs-review
```

Review the emitted dual-stack agent interfaces, MAC and boot-disk hints against the facility
inventory. Bind the UCS policies to the facility's existing pools, QoS, and adapter definitions.
Add the vendor's exact-version CLIFE Day 1 bundle to the private install directory. Preserve the
generated CiliumConfig and Network settings and verify the corresponding vendor package and
OpenShift release against the site's approved support matrix. Check the management Cilium
agent and enterprise BGP CRDs before beginning GitOps networking.

For an executable private cluster directory, run the renderer with `--cluster`, `--executable`,
`--pull-secret-file`, `--ssh-key-file`, `--registry-ca-file` and a new `--output` outside the checkout.
The placeholder files under [generated](../generated/) are review artifacts. Keep enriched output
out of source control. The site Compute owner controls installation and validates the effective
configuration before generating an ISO. Existing consumer automation that assumes
a directory-based bootstrap uses a different contract. Use the root Application file
reported in the generated metadata and the [manual bootstrap procedure](../docs/manual-sync.md).
