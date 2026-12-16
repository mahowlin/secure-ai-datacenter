#!/usr/bin/env python3
"""Render the native seven-band dual-stack L2Bridge GitOps source."""

import argparse
from pathlib import Path

import yaml

from artifacts import write_files
from gitops_renderer import render_native_gitops
from resolver import management_site, resolve


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, required=True, help="New directory for the reviewed output")
    args = parser.parse_args()
    try:
        files = render_native_gitops(management_site(resolve(args.root)))
        write_files(args.output, files)
    except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError) as exc:
        parser.exit(1, f"ERROR: {exc}\n")
    print(f"Rendered {len(files)} seven-band files into {args.output}")


if __name__ == "__main__":
    main()
