"""Shared filesystem and YAML handling for local render entrypoints."""

from pathlib import Path
import tempfile

import yaml


REPOS = {
    "secure-ai-fabric": "data",
    "secure-ai-compute": "data",
    "secure-ai-gitops": ".",
}


class PortableDumper(yaml.SafeDumper):
    def ignore_aliases(self, data):
        return True


def yaml_text(document):
    return yaml.dump(document, Dumper=PortableDumper, sort_keys=False)


def write_files(output, files, *, private=False):
    """Create a review directory from a complete rendered set."""
    output = Path(output)
    if output.exists() or output.is_symlink():
        raise ValueError(f"{output}: choose a new output directory")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".render-", dir=output.parent) as temp:
        tree = Path(temp) / "tree"
        tree.mkdir(mode=0o700 if private else 0o755)
        for relative, content in files.items():
            path = Path(relative)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError(f"unsafe output path {path}")
            target = tree / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content)
            if private:
                target.chmod(0o600)
        tree.rename(output)
