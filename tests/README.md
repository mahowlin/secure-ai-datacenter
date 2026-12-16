# Renderer validation

With dependencies installed as described in [README](../README.md), run

```bash
python -m unittest discover -s tests -v
```

The integration tests edit real input files in a temporary directory, run all four
renderers, verify the changed Fabric, Compute and GitOps fields, and test rejection
of invalid input and semantically altered output. The tests use no cluster credentials.
