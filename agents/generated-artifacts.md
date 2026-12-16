# Verify generated artifacts

Each target owns the paths listed in [artifact-manifest.yaml](../generated/artifact-manifest.yaml).
The manifest records hashes for both declared inputs and generated outputs. Run [the integrated
procedure](integrated.md) to create a fresh three-target comparison set. Each consumer imports
its own listed files and preserves unrelated site content.

```bash
python scripts/verify-artifact-manifest.py --manifest generated/artifact-manifest.yaml \
  --repo secure-ai-compute --target-root generated/repos/secure-ai-compute/data --fail-on-extra
python scripts/validate-gitops-output.py --root generated/repos/secure-ai-gitops
```

The GitOps check validates Kubernetes identity, Argo destinations, placement and networking
fields without consulting recorded hashes. The manifest verifier separately checks exact bytes.
Follow the appropriate receiving repository's local review and apply process on the intended
site. Keep runtime trust and secret resources private.
