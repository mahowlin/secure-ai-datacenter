#!/usr/bin/env python3
"""Describe the exact generated ownership and the input revision by content."""

import argparse
from hashlib import sha256
from pathlib import Path

import yaml

from artifacts import REPOS, yaml_text
from resolver import read_yaml, resolve


def files_below(root):
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"{path}: symlinks are excluded from artifact inventories")
        if path.is_file() and not any(part.startswith(".") or part == "__pycache__"
                                      for part in path.relative_to(root).parts):
            yield path


def checksum(path):
    return sha256(path.read_bytes()).hexdigest()


def manifest(root, generated):
    repo_map = read_yaml(root / "repo-map.yaml")
    sites = resolve(root)
    source = {
        "repository": repo_map["repository"],
        "inputs": [{"path": path.relative_to(root).as_posix(), "sha256": checksum(path)}
                   for path in sorted([
                       root / "platform-release.yaml", root / "repo-map.yaml",
                       *files_below(root / "data"), *files_below(root / "templates"),
                   ])],
        "release": [{"cluster": site.name, "version": site.minor, "releaseImage": site.release_image,
                     "clifeImage": site.release["isovalent"]["clife"]} for site in sites],
    }
    targets = []
    for repo, destination in REPOS.items():
        relative = Path("repos") / repo / destination
        subtree = generated / relative
        entries = [{"path": path.relative_to(subtree).as_posix(), "sha256": checksum(path)}
                   for path in files_below(subtree)]
        if not entries:
            raise ValueError(f"{relative}: artifact ownership must contain rendered files")
        targets.append({"repo": repo, "sourceRoot": f"generated/{relative}", "targetRoot": destination, "files": entries})
    return {"apiVersion": "datacenter.example.com/v1alpha1", "kind": "GeneratedArtifactManifest",
            "source": source, "targets": targets}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--generated", type=Path, help="Alternative generated root")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    generated = args.generated or args.root / "generated"
    output = args.output or generated / "artifact-manifest.yaml"
    try:
        body = manifest(args.root, generated)
        output.write_text(yaml_text(body))
    except (OSError, ValueError, TypeError, KeyError, yaml.YAMLError) as exc:
        parser.exit(1, f"ERROR: {exc}\n")
    print(f"Wrote {sum(len(item['files']) for item in body['targets'])} artifact hashes to {output}")


if __name__ == "__main__":
    main()
