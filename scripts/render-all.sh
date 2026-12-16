#!/usr/bin/env bash
# Produce a fresh set of Fabric, Compute, and GitOps review artifacts.
set -euo pipefail

if [[ $# != 1 ]]; then
  printf 'Usage: %s NEW-OUTPUT-DIRECTORY\n' "$0" >&2
  exit 2
fi
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
out="$1"
if [[ -e "$out" || -L "$out" ]]; then
  printf 'Choose a new output directory: %s\n' "$out" >&2
  exit 1
fi
mkdir -p "$(dirname "$out")"
work="$(mktemp -d "$(dirname "$out")/.datacenter-render.XXXXXXXX")"
trap 'rm -rf -- "$work"' EXIT

python3 "$root/scripts/validate-contract.py"
python3 "$root/scripts/render-aci.py" --output "$work/repos/secure-ai-fabric/data"
python3 "$root/scripts/render-ocp.py" --output "$work/repos/secure-ai-compute/data/openshift"
python3 "$root/scripts/render-ucs.py" --output "$work/repos/secure-ai-compute/data/ucs"
python3 "$root/scripts/render-gitops.py" --output "$work/repos/secure-ai-gitops"
python3 "$root/scripts/validate-gitops-output.py" --root "$work/repos/secure-ai-gitops"
python3 "$root/scripts/write-artifact-manifest.py" --generated "$work"
mv -- "$work" "$out"
