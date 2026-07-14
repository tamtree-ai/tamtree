"""P10.7 release gate: one version, everywhere.

Asserts that the release version agrees across every place it is declared, so a
`v0.1.0` tag can never publish an image/chart/release that disagrees with the
code:

- the root `pyproject.toml` `[project].version` (with any `.devN`/`.rcN`
  pre-release suffix stripped — the release bump removes `.dev0`),
- the Helm chart `version` **and** `appVersion` (`deploy/helm/tamtree/Chart.yaml`),
- the top entry of `CHANGELOG.md` (Keep a Changelog `## [x.y.z]` heading),
- and, when invoked from the release workflow, the pushed tag (`--tag v0.1.0`).

Usage:
    python scripts/check_release_version.py            # cross-check the tree
    python scripts/check_release_version.py --tag v0.1.0   # also match the tag

Exit 0 when everything agrees; exit 1 with a diff otherwise.
"""

from __future__ import annotations

import argparse
import re
import sys
import tomllib
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_CHART = _ROOT / "deploy" / "helm" / "tamtree" / "Chart.yaml"
_CHANGELOG = _ROOT / "CHANGELOG.md"
_PYPROJECT = _ROOT / "pyproject.toml"

# Strip a PEP 440 pre-release/dev suffix so "0.1.0.dev0" -> "0.1.0".
_PRERELEASE = re.compile(r"[.-]?(?:dev|rc|a|b|alpha|beta|post)\d*$", re.IGNORECASE)


def _base_version(version: str) -> str:
    return _PRERELEASE.sub("", version.strip())


def _pyproject_version() -> str:
    data = tomllib.loads(_PYPROJECT.read_text())
    return _base_version(str(data["project"]["version"]))


def _chart_versions() -> tuple[str, str]:
    text = _CHART.read_text()
    version = re.search(r"^version:\s*\"?([^\"\s]+)\"?", text, re.MULTILINE)
    app = re.search(r"^appVersion:\s*\"?([^\"\s]+)\"?", text, re.MULTILINE)
    if version is None or app is None:
        raise ValueError("Chart.yaml is missing `version` or `appVersion`")
    return version.group(1), app.group(1)


def _changelog_version() -> str:
    for line in _CHANGELOG.read_text().splitlines():
        match = re.match(r"##\s*\[(\d+\.\d+\.\d+)\]", line.strip())
        if match:
            return match.group(1)
    raise ValueError("CHANGELOG.md has no `## [x.y.z]` release heading")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", help="a pushed tag to match (e.g. v0.1.0)")
    args = parser.parse_args()

    py = _pyproject_version()
    chart_version, chart_app = _chart_versions()
    changelog = _changelog_version()
    sources = {
        "pyproject.toml": py,
        "Chart.yaml version": chart_version,
        "Chart.yaml appVersion": chart_app,
        "CHANGELOG.md": changelog,
    }
    if args.tag is not None:
        sources["git tag"] = _base_version(args.tag.lstrip("v"))

    distinct = set(sources.values())
    if len(distinct) == 1:
        print(f"release version OK: {distinct.pop()} (agrees across {len(sources)} sources)")
        return 0

    print("release version MISMATCH:", file=sys.stderr)
    for name, value in sources.items():
        print(f"  {name:24} {value}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
