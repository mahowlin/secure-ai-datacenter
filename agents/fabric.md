# Stage Fabric locally

Confirm leaf IDs, uplinks, path bindings, VLAN ownership and the site router advertisement policy
from [the network catalogue](../data/networks/example-site.yaml). The NAC fragments assume existing
fabric node records and access infrastructure. Merge and validate them with that site configuration.

## Dedicated generated scan root

```bash
: "${PLATFORM_ROOT:?Set the Datacenter source path}"
: "${PLATFORM_PYTHON:?Set the path to the Python environment}"
FABRIC_STAGE=$(mktemp -d)
"$PLATFORM_PYTHON" "$PLATFORM_ROOT/scripts/render-aci.py" --root "$PLATFORM_ROOT" --output "$FABRIC_STAGE/data"
"$PLATFORM_PYTHON" "$PLATFORM_ROOT/scripts/verify-artifact-manifest.py" \
  --manifest "$PLATFORM_ROOT/generated/artifact-manifest.yaml" --repo secure-ai-fabric \
  --target-root "$FABRIC_STAGE/data" --fail-on-extra
```

The exact check above assumes the shipped inputs used for the manifest. For edited inputs,
generate a fresh manifest with [the integrated procedure](integrated.md). The scratch scan excludes
existing site files. Review the real site's NAC plan before any authorized application.
Compare the management API and direct worker peers separately using [the topology](../docs/topology.md).
