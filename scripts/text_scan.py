"""Shared machinery for the text checks over the published tree.

`check_edition_boundary.py` and `check_internal_refs.py` both scan what git
would publish for a set of named patterns and fail on any hit that an
allow-list (`path:rule`, one per line) does not permit. A stale allow-list
entry fails too, so each list only ever shrinks unless a new entry is reviewed
in.
"""

import os
import re
import subprocess
from collections.abc import Iterable
from pathlib import Path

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

Rules = dict[str, re.Pattern[str]]
Hits = dict[tuple[str, str], list[int]]


def published_files(roots: Iterable[str] = ()) -> list[Path]:
    """The files git would publish under `roots` (everything when empty):
    tracked, plus untracked ones that are not ignored (so a new file is checked
    before its first commit). A gitignored file never ships, so a local
    lockfile or build output cannot fail a check. Outside a git checkout, every
    file under `roots`."""
    roots = tuple(roots)
    try:
        listed = subprocess.run(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", *roots],
            capture_output=True,
            check=True,
        ).stdout.decode()
    except (OSError, subprocess.CalledProcessError):
        return _walked_files(roots or (".",))
    return [
        path
        for path in sorted(Path(name) for name in listed.split("\0") if name)
        if path.is_file() and not SKIP_DIRS.intersection(path.parts)
    ]


def _walked_files(roots: tuple[str, ...]) -> list[Path]:
    found: list[Path] = []
    for root in roots:
        if Path(root).is_file():
            found.append(Path(root))
            continue
        if not Path(root).is_dir():
            continue
        for directory, subdirs, names in os.walk(root):
            subdirs[:] = sorted(d for d in subdirs if d not in SKIP_DIRS)
            found.extend(Path(directory) / name for name in sorted(names))
    return found


def scan(files: Iterable[Path], rules: Rules) -> Hits:
    """(path, rule) -> the line numbers that match."""
    hits: Hits = {}
    for path in files:
        try:
            if path.stat().st_size > MAX_BYTES:
                continue
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue  # unreadable or binary: no text to check
        for number, line in enumerate(text.splitlines(), start=1):
            for rule, pattern in rules.items():
                if pattern.search(line):
                    hits.setdefault((path.as_posix(), rule), []).append(number)
    return hits


def load_allowed(allow_file: Path, rules: Rules) -> set[tuple[str, str]]:
    allowed: set[tuple[str, str]] = set()
    if not allow_file.is_file():
        return allowed
    for raw in allow_file.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        path, _, rule = line.rpartition(":")
        if not path or rule not in rules:
            raise SystemExit(f"{allow_file}: not `path:rule` with a known rule: {raw!r}")
        allowed.add((path, rule))
    return allowed


def run_check(
    argv: list[str],
    *,
    name: str,
    what: str,
    fix: str,
    files: Iterable[Path],
    rules: Rules,
    allow_file: Path,
) -> int:
    """Scan, compare with the allow-list and report. `--list` prints every hit
    in allow-list form, to seed or audit the file."""
    hits = scan(files, rules)
    if "--list" in argv:
        for path, rule in sorted(hits):
            print(f"{path}:{rule}")
        return 0

    allowed = load_allowed(allow_file, rules)
    errors = sorted(key for key in hits if key not in allowed)
    stale = sorted(key for key in allowed if key not in hits)

    if errors:
        print(f"{name} FAILED: {what}")
        for path, rule in errors:
            lines = ", ".join(str(n) for n in hits[(path, rule)][:8])
            print(f"  {path}: rule `{rule}` at line {lines}")
        print(fix)
    if stale:
        print(f"{name} FAILED: stale entries in {allow_file} (nothing matches):")
        for path, rule in stale:
            print(f"  {path}:{rule}")
    if errors or stale:
        return 1
    print(f"{name} passed ({len(allowed)} allowed references).")
    return 0
