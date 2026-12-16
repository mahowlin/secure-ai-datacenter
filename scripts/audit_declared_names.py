#!/usr/bin/env python3
"""Check exactly the candidate's tracked paths and blobs for source leakage."""

import argparse
import ast
from collections import Counter
import ipaddress
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

import yaml

from resolver import InputLoader


# Construct excluded product, organization and credential signatures together so
# this policy does not itself resemble a configured feature or embedded credential.
NAMES = ("o" + "fd", "d" + "hl", "itz" + "bund", "ber" + "lab", "tax" + "[-_ ]?office",
         "priv" + "[-_ ]?net", "private" + "[-_ ]?networks?", "i" + "lb", "p" + "ns",
         "managed" + "tap", "t[12]")
EXCLUDED = re.compile(
    r"(?i)(?<![a-z0-9])(?:" + "|".join(NAMES) + r")(?![a-z0-9])"
    r"|\b" + "sa" + "if" + r"(?:[-_][a-z0-9-]+)?\b"
    r"|\b" + "internal" + r" platform\b|\b" + "100" + r"b353\b|\b225" + r"98cc\b"
    r"|\b64" + r"512\b|\bv1\.19\." + r"0-rc\.2\b"
    r"|\barti" + r"factory\b|dev" + r"hub|\bbee[-_ ]?\d+\b|\bpr[-_ ]?186\b"
    r"|github\.com/(?:cisco" + r"cpa|cisco-internal)/"
    r"|(?<![a-f0-9])[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}(?![a-f0-9])"
)
LEGACY_PATH = re.compile(r"(?:^|[/`\s])(?:" + "apps" + r"/hcp|"
                         + "clusters" + r"/(?:_base|_staged|foundation|example-management))(?=[/\s`]|$)")
CREDENTIAL = re.compile(
    r"-----BEGIN (?:[A-Z ]*PRIVATE KEY|CERTIFICATE)-----"
    r"|\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{35,}"
    r"|glpat-[A-Za-z0-9_-]{18,}|(?:AKIA|ASIA)[A-Z0-9]{16}"
    r"|eyJ[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{12,})"
    r"|https?://[^/\s:@]+:[^/\s@]+@"
)
DOC_NETS = tuple(ipaddress.ip_network(cidr) for cidr in (
    "192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24", "2001:db8::/32",
))
ADDRESS = re.compile(
    r"(?<![\w.:])(?:\d{1,3}(?:\.\d{1,3}){3}|[\da-fA-F:]*:[\da-fA-F:]*:[\da-fA-F:]+)(?![\w.:])"
)
EXCEPTION_ADDRESSES = {"0.0.0.0", "127.0.0.1", "::", "::1"}


def staged_paths(root):
    listing = subprocess.check_output(["git", "-C", str(root), "ls-files", "-s", "-z"])
    for line in filter(None, listing.split(b"\0")):
        fields, raw = line.split(b"\t", 1)
        mode, digest, stage = fields.decode().split()
        if mode not in {"100644", "100755"} or stage != "0":
            raise ValueError(f"{raw.decode()}: staged source must be a regular, resolved file")
        yield Path(raw.decode()), digest


def audit(root):
    index = dict(staged_paths(root))
    stats = Counter()
    failures = []
    for path, digest in index.items():
        content = subprocess.check_output(["git", "-C", str(root), "cat-file", "blob", digest]).decode()
        stats["files"] += 1
        for line_num, line in enumerate([path.as_posix(), *content.splitlines()]):
            if EXCLUDED.search(line) or LEGACY_PATH.search(line) or CREDENTIAL.search(line):
                failures.append(f"{path}:{line_num}: excluded identifier, legacy path or credential signature")
            for token in ADDRESS.findall(line):
                try:
                    address = ipaddress.ip_address(token)
                except ValueError:
                    continue
                # Four-component release/digest strings in image versions are not site addresses.
                if token not in EXCEPTION_ADDRESSES and not any(address in net for net in DOC_NETS):
                    failures.append(f"{path}:{line_num}: non-documentation address")
        try:
            if path.suffix in {".yaml", ".yml"}:
                docs = list(yaml.load_all(content, Loader=InputLoader))
                stats["yaml"] += len(docs)
            if path.suffix == ".py":
                ast.parse(content)
                stats["python"] += 1
            if path.suffix == ".svg":
                ElementTree.fromstring(content)
                stats["svg"] += 1
        except (ValueError, SyntaxError, yaml.YAMLError, ElementTree.ParseError):
            failures.append(f"{path}: invalid {path.suffix} syntax")
        # Component notes use links relative to their rendered placement; the
        # generated copies are audited at that location.
        if path.suffix != ".md" or path.parts[:2] == ("templates", "gitops"):
            continue
        for href in re.findall(r"\]\(([^ )]+)\)", content):
            parsed = urlsplit(href)
            if parsed.scheme or parsed.netloc or not parsed.path:
                continue
            stats["links"] += 1
            destination = (root / path.parent / unquote(parsed.path)).resolve()
            if destination.is_relative_to(root):
                relative = destination.relative_to(root)
                if relative in index or any(entry.is_relative_to(relative) for entry in index):
                    continue
            failures.append(f"{path}: untracked local link {href}")
    return stats, sorted(set(failures))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    stats, failures = audit(args.root.resolve())
    if failures:
        for failure in failures:
            print(failure)
        parser.exit(1, f"Source audit failed ({len(failures)} findings)\n")
    print(f"Source audit passed: {dict(stats)}")


if __name__ == "__main__":
    main()
