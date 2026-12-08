"""Edition boundary check: the core never names an application extension,
nor any particular hosted deployment of Tamtree.

The core offers hooks with open defaults. It may not import, name or point at
the code that fills them, so that code can live in another repository and the
core builds, tests and ships without it.

This scans the published tree (what git tracks, never a gitignored file) for
the strings that would tie the two together.
A hit is an error unless `scripts/edition_boundary_allow.txt` lists it as
`path:rule`. The allow-list is for text that describes the boundary itself; a
new entry needs the same review as the hit it permits.

Run from the repository root: `python3 scripts/check_edition_boundary.py`.
`--list` prints every hit in allow-list form, to seed or audit the file.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

ROOTS = (
    "packages",
    "plugins",
    "docs",
    "clients",
    "schemas",
    "examples",
    "e2e",
    "deploy",
    ".github",
    "README.md",
    "RELEASING.md",
    "CONTRIBUTING.md",
    "CHANGELOG.md",
    "SECURITY.md",
    "CODE_OF_CONDUCT.md",
    "GOVERNANCE.md",
    "TRADEMARKS.md",
    "CONTRIBUTOR_LICENSE_AGREEMENT.md",
)
SKIP_DIRS = {
    ".git",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".terraform",
    ".venv",
    "__pycache__",
    "build",
    "coverage",
    "dist",
    "node_modules",
    "playwright-report",
    "site",
    "test-results",
}
MAX_BYTES = 4_000_000
ALLOW_FILE = Path("scripts/edition_boundary_allow.txt")

# rule name -> pattern. A rule name is what the allow-list cites.
RULES: dict[str, re.Pattern[str]] = {
    # The extension's Python package.
    "python-package": re.compile(r"tamtree[_-]ee\b"),
    # The extension's JavaScript packages.
    "js-package": re.compile(r"@tamtree/ee-"),
    # A path into the extension's folder: `ee/` as a whole path segment.
    "folder": re.compile(r"(?<![A-Za-z0-9_.\-])ee/"),
    # A feature built in the extension, by its product name, table prefix or
    # mount point. The bare word is ordinary English ("help desk") and stays
    # allowed; these three forms are not.
    "feature-name": re.compile(r"knowledge[ _\-]?desk|\bdesk_[a-z]|/x/desk\b", re.IGNORECASE),
    # A particular hosted deployment of Tamtree: its host, bucket, role,
    # private repository or product name, or the provider it runs on. The
    # core is a self-hostable product; how one operator hosts it is not its
    # business. `tamtree-cloud-functions` (an AWS policy name for the
    # Functions feature) and `tamtree-app-runtime` are not deployments.
    "hosted-deployment": re.compile(
        r"tamtree-app(?![\w-])|tamtree-app-assets|tamtree-broker"
        r"|tamtree[-_ ]cloud(?!-functions)|lightsail",
        re.IGNORECASE,
    ),
}


def _files() -> list[Path]:
    """The files git would publish under `ROOTS`: tracked, plus untracked ones
    that are not ignored (so a new file is checked before its first commit).
    A gitignored file never ships, so a local lockfile or build output cannot
    fail the check. Outside a git checkout, every file under `ROOTS`."""
    try:
        listed = subprocess.run(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", *ROOTS],
            capture_output=True,
            check=True,
        ).stdout.decode()
    except (OSError, subprocess.CalledProcessError):
        return _walked_files()
    return [
        path
        for path in sorted(Path(name) for name in listed.split("\0") if name)
        if path.is_file() and not SKIP_DIRS.intersection(path.parts)
    ]


def _walked_files() -> list[Path]:
    found: list[Path] = []
    for root in ROOTS:
        if Path(root).is_file():
            found.append(Path(root))
            continue
        if not Path(root).is_dir():
            continue
        for directory, subdirs, names in os.walk(root):
            subdirs[:] = sorted(d for d in subdirs if d not in SKIP_DIRS)
            found.extend(Path(directory) / name for name in sorted(names))
    return found


def _hits() -> dict[tuple[str, str], list[int]]:
    """(path, rule) -> the line numbers that match."""
    hits: dict[tuple[str, str], list[int]] = {}
    for path in _files():
        try:
            if path.stat().st_size > MAX_BYTES:
                continue
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue  # unreadable or binary: nothing to name anything with
        for number, line in enumerate(text.splitlines(), start=1):
            for rule, pattern in RULES.items():
                if pattern.search(line):
                    hits.setdefault((path.as_posix(), rule), []).append(number)
    return hits


def _allowed() -> set[tuple[str, str]]:
    allowed: set[tuple[str, str]] = set()
    if not ALLOW_FILE.is_file():
        return allowed
    for raw in ALLOW_FILE.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        path, _, rule = line.rpartition(":")
        if not path or rule not in RULES:
            raise SystemExit(f"{ALLOW_FILE}: not `path:rule` with a known rule: {raw!r}")
        allowed.add((path, rule))
    return allowed


def main(argv: list[str]) -> int:
    hits = _hits()
    if "--list" in argv:
        for path, rule in sorted(hits):
            print(f"{path}:{rule}")
        return 0

    allowed = _allowed()
    errors = sorted(key for key in hits if key not in allowed)
    stale = sorted(key for key in allowed if key not in hits)

    if errors:
        print(
            "edition boundary check FAILED: "
            "the core names an application extension or a deployment."
        )
        for path, rule in errors:
            lines = ", ".join(str(n) for n in hits[(path, rule)][:8])
            print(f"  {path}: rule `{rule}` at line {lines}")
        print(f"Remove the reference, or list it in {ALLOW_FILE} if it describes the boundary.")
    if stale:
        print(f"edition boundary check FAILED: stale entries in {ALLOW_FILE} (nothing matches):")
        for path, rule in stale:
            print(f"  {path}:{rule}")
    if errors or stale:
        return 1
    print(f"edition boundary check passed ({len(allowed)} allowed references).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
