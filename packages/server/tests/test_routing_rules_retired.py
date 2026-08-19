"""`routing_rules` (0020) is unread — nothing outside the migrations touches it.

The table is deliberately still there and still populated. It stays for one
release so an app rollback mid-deploy finds it intact; the `DROP TABLE` is a
later revision (phase F of `changes/2026-08-19-model-collections`).

This is what keeps that drop a one-liner. A table nothing reads accumulates
readers the moment someone greps for "the routing rules" and finds a real table
with real rows in it — and the drop then fails in staging rather than in review.
The scan is deliberately dumb: it is not a dependency analyzer, it is a tripwire
that fires the moment the name reappears in code.
"""

from pathlib import Path

import tamtree_server

REPO_ROOT = Path(tamtree_server.__file__).resolve().parents[3]
MIGRATIONS = Path(tamtree_server.__file__).parent / "migrations"

#: Where a reference is legitimate. The migrations own the table's whole life —
#: the 0020 that created it, the one that backfilled out of it, and the one that
#: will drop it. This file names it in prose, which is the point of it.
ALLOWED = (MIGRATIONS, Path(__file__).resolve())

SCANNED_SUFFIXES = (".py", ".ts", ".tsx")


def _is_allowed(path: Path) -> bool:
    return any(path == allowed or allowed in path.parents for allowed in ALLOWED)


def test_nothing_outside_the_migrations_references_routing_rules() -> None:
    offenders: list[str] = []
    for package in (REPO_ROOT / "packages", REPO_ROOT / "e2e"):
        if not package.is_dir():
            continue
        for path in package.rglob("*"):
            if (
                path.suffix not in SCANNED_SUFFIXES
                or not path.is_file()
                or "node_modules" in path.parts
                or _is_allowed(path.resolve())
            ):
                continue
            if "routing_rules" in path.read_text(encoding="utf-8", errors="ignore"):
                offenders.append(str(path.relative_to(REPO_ROOT)))
    assert not offenders, (
        "`routing_rules` is retired and awaiting its DROP — these files still"
        f" reference it: {sorted(offenders)}"
    )
