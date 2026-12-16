#!/usr/bin/env python3
"""Check that the inputs resolve into a coherent dual-stack site."""

import argparse
from pathlib import Path

import yaml

from resolver import resolve


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        sites = resolve(args.root)
    except (OSError, ValueError, TypeError, KeyError, yaml.YAMLError) as exc:
        parser.exit(1, f"INVALID: {exc}\n")
    for site in sites:
        print(f"VALID: {site.name}, OpenShift {site.minor}, {len(site.nodes)} management nodes, "
              f"{len(site.tenants)} hosted tenants, fabric ASN {site.fabric['asn']}")


if __name__ == "__main__":
    main()
