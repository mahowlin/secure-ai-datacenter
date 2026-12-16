#!/usr/bin/env python3
"""Verify a render against the manifest's exact relative file ownership."""

import argparse
from hashlib import sha256
from pathlib import Path
import re

import yaml

from artifacts import REPOS
from resolver import read_yaml


def check(manifest_path, repo, root, strict):
    manifest = read_yaml(manifest_path)
    targets = [target for target in manifest["targets"] if target["repo"] == repo]
    if len(targets) != 1 or targets[0]["targetRoot"] != REPOS[repo]:
        raise ValueError("manifest must identify exactly one matching target")
    expected = {}
    for entry in targets[0]["files"]:
        path = Path(entry["path"])
        digest = entry["sha256"]
        if path.is_absolute() or ".." in path.parts or path in expected or not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise ValueError(f"invalid manifest ownership for {path}")
        expected[path] = digest
    if not expected or any(path.is_symlink() for path in root.rglob("*")):
        raise ValueError("manifest must have owned files and the target must not use symlinks")
    for path, digest in expected.items():
        target = root / path
        if not target.is_file() or sha256(target.read_bytes()).hexdigest() != digest:
            raise ValueError(f"{repo}: missing artifact or checksum mismatch: {path}")
    if strict:
        actual = {path.relative_to(root) for path in root.rglob("*") if path.is_file()}
        if actual != set(expected):
            raise ValueError(f"{repo}: unowned files: {', '.join(map(str, sorted(actual - set(expected))))}")
    return len(expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--repo", choices=REPOS, required=True)
    parser.add_argument("--target-root", type=Path, required=True)
    parser.add_argument("--fail-on-extra", action="store_true")
    args = parser.parse_args()
    try:
        count = check(args.manifest, args.repo, args.target_root, args.fail_on_extra)
    except (OSError, ValueError, TypeError, KeyError, yaml.YAMLError) as exc:
        parser.exit(1, f"INVALID: {exc}\n")
    print(f"VALID: {args.repo} {count} owned artifacts")


if __name__ == "__main__":
    main()
