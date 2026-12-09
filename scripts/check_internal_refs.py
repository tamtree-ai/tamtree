"""Internal-reference check: published text explains itself.

Comments, docstrings, package descriptions, chart and schema text, example
templates and scaffolded files are read by people who only have this
repository. A code that points at a document they cannot open (a spec section,
a task or decision number, a review finding) tells them nothing, so each of
these says the thing in plain language instead.

This scans every file git would publish for the code shapes below. A hit is an
error unless `scripts/internal_refs_allow.txt` lists it as `path:rule`. The
allow-list is for false positives (an SVG path, test data) and for executed SQL
in landed migrations, which never changes; a new entry needs the same review as
the hit it permits.

Run from the repository root: `python3 scripts/check_internal_refs.py`.
`--list` prints every hit in allow-list form, to seed or audit the file.
"""

import re
import sys
from pathlib import Path

from text_scan import published_files, run_check

ALLOW_FILE = Path("scripts/internal_refs_allow.txt")

# Lockfiles are generated and name only packages.
SKIP_NAMES = {"uv.lock", "pnpm-lock.yaml"}

# rule name -> pattern. A rule name is what the allow-list cites.
RULES: dict[str, re.Pattern[str]] = {
    # A numbered section of a design document: `§12`, `§ 17.9`.
    "section": re.compile(r"§ ?\d"),
    # A task number: `P5.2`, `P10.14`.
    "task": re.compile(r"\bP\d{1,2}\.\d{1,2}\b"),
    # A decision number: `D17`, `DP-B`, `D-RT4`, or a decision record.
    "decision": re.compile(r"\b(?:DP-[A-Z]|D\d{1,2}|D-[A-Z]{1,3}\d{1,2})\b|\bADRs?\b"),
    # A review finding or rule code: `SEC-D1`, `R3-F-001`, `F-T6-2`, `B4-1`,
    # `BC5`, `REM-4`, a numbered workstream `WS8`.
    "finding": re.compile(
        r"\bSEC-?[A-Z]{0,2}\d|\bR\d{1,2}-F-\d|\bF-T\d-\d|\bB\d-\d\b|\bBC\d\b|\bREM-\d|\bWS\d\b"
    ),
    # Pointers at planning material rather than at anything in this tree.
    "planning": re.compile(
        r"\broadmap\b|\bsession note|\bplanning (?:folder|repo)|\barchitecture review\b",
        re.IGNORECASE,
    ),
}


def main(argv: list[str]) -> int:
    files = [
        path
        for path in published_files()
        # SVG path data is all letters and digits.
        if path.name not in SKIP_NAMES and path.suffix != ".svg"
    ]
    return run_check(
        argv,
        name="internal reference check",
        what="published text cites a code a reader of this repository cannot look up.",
        fix=f"Say it in plain language, or list it in {ALLOW_FILE} if it is a false positive.",
        files=files,
        rules=RULES,
        allow_file=ALLOW_FILE,
    )


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
