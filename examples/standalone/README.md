# Single-node OpenShift example

Use these independent, documentation-only site inputs with the Datacenter Compute renderer.
The example uses a dual-stack management bond and three reviewed configuration files for an
Agent-based installation.

```bash
python scripts/render-ocp.py --root examples/standalone --output /tmp/standalone-compute
```

See the [installation procedure](../../agents/installation.md) for private credential
enrichment and release prerequisites. The standalone role has no HostedClusters.
