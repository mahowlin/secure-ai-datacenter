# Local renderer entrypoints

- `render-all.sh NEW-OUTPUT` builds and verifies the full three-repository review tree.
- `render-aci.py`, `render-ocp.py`, `render-ucs.py` and `render-gitops.py` accept an alternate
  `--root` for a declared site and write into a fresh `--output`.
- `validate-contract.py` validates site inputs. `validate-gitops-output.py` checks Argo and
  payload semantics. `verify-artifact-manifest.py` checks exact output ownership.
- `audit_declared_names.py` checks the current Git index. Stage the reviewed source before
  running it locally.

See [the reproducible integrated sequence](../agents/integrated.md).
