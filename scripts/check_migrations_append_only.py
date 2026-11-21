"""Migrations already on `main` are append-only (CI-enforced, §10.1).

`test_migrations_linear.py` catches a *forked* history: two branches each
adding "the next" migration leave two heads, and the PR goes red. It cannot
catch the repair that looks tidiest and is silently wrong.

Timestamp revision ids do not order anything — alembic walks `down_revision`
and ignores the id entirely. So when B has landed and A rebases, A goes on top
of B regardless of whose timestamp is larger. Sorting the chain by timestamp
instead — giving A the earlier slot by re-pointing the *landed* migration's
`down_revision` at A — produces a history that is single-headed, perfectly
linear, and passes every other gate:

    0084 -> A -> B          fresh database: runs A then B, correct
                            database already stamped at B: runs NOTHING

The already-deployed database is at B, alembic considers everything up to B
applied, and A's DDL never executes. No error, on either side: fresh
environments get the table and production does not. `check_schema_revision`
compares the database against the packaged head and finds them equal, so the
boot preflight is silent too.

The edit that causes this is the one thing it always requires — changing the
structure of a migration that is already on `main`. That is what this refuses:
once a revision has landed, its `revision`, its `down_revision`, its filename
and its existence are frozen. Fix a fork by re-pointing YOUR migration at the
current head; never by moving a landed one out of the way.

Scope is deliberately the chain structure, not file contents. Editing the body
of a landed migration is dangerous in the same way (an already-migrated
database will not re-run it), but it is also how a migration that has never
been deployed anywhere gets legitimately fixed, so it stays a review question.
Re-parenting has no legitimate use at all.
"""

import argparse
import ast
import subprocess
import sys
from pathlib import Path

VERSIONS_DIR = Path("packages/server/tamtree_server/migrations/versions")
DEFAULT_BASE = "origin/main"

#: Landed revisions whose *file* may be renamed, the revision id and parent
#: unchanged. Alembic records the id, not the filename, so such a rename is
#: safe; it is still refused by default so that one is always deliberate.
RENAME_ALLOWED = frozenset({"0064"})


def _git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], capture_output=True, text=True)


def _chain(source: str) -> tuple[object, object]:
    """`(revision, down_revision)` from a migration's module-level assignments.

    Anything that is not a plain literal comes back as the sentinel string
    below, which compares unequal to itself only if it genuinely differs —
    good enough, since the comparison is base-vs-branch of the same file.
    """
    values: dict[str, object] = {}
    for node in ast.parse(source).body:
        if not isinstance(node, ast.Assign):
            continue
        for target in node.targets:
            if isinstance(target, ast.Name) and target.id in {"revision", "down_revision"}:
                try:
                    values[target.id] = ast.literal_eval(node.value)
                except ValueError:
                    values[target.id] = f"<non-literal {ast.dump(node.value)}>"
    return values.get("revision"), values.get("down_revision")


def _landed(base: str) -> dict[str, str]:
    """`{path: content}` for every migration present at `base`."""
    listing = _git("ls-tree", "-r", "--name-only", base, "--", str(VERSIONS_DIR))
    if listing.returncode != 0:
        raise SystemExit(
            f"cannot list migrations at {base!r}: {listing.stderr.strip()}\n"
            f"In CI this means the checkout is shallow — actions/checkout needs\n"
            f"`with: {{ fetch-depth: 0 }}` for this job. Locally: `git fetch origin main`."
        )
    files: dict[str, str] = {}
    for path in listing.stdout.split():
        if not path.endswith(".py") or "__pycache__" in path:
            continue
        show = _git("show", f"{base}:{path}")
        if show.returncode == 0:
            files[path] = show.stdout
    return files


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base",
        default=DEFAULT_BASE,
        help=f"the ref whose migrations are frozen (default: {DEFAULT_BASE})",
    )
    base = parser.parse_args().base

    if _git("rev-parse", "--verify", "--quiet", f"{base}^{{commit}}").returncode != 0:
        raise SystemExit(
            f"base ref {base!r} does not exist, so nothing can be compared against it.\n"
            f"A gate that cannot resolve its baseline must fail, not pass quietly.\n"
            f"In CI: give the job `with: {{ fetch-depth: 0 }}`. Locally: `git fetch origin main`."
        )

    landed = _landed(base)
    # Where each landed revision id lives now, so a rename reports as a rename
    # rather than as a deletion plus an unrelated addition.
    on_disk: dict[object, Path] = {}
    for path in VERSIONS_DIR.glob("*.py"):
        revision, _ = _chain(path.read_text(encoding="utf-8"))
        if revision is not None:
            on_disk[revision] = path

    errors: list[str] = []
    for path_str, base_source in sorted(landed.items()):
        path = Path(path_str)
        revision, down_revision = _chain(base_source)

        if not path.exists():
            moved = on_disk.get(revision)
            if (
                moved is not None
                and revision in RENAME_ALLOWED
                and _chain(moved.read_text(encoding="utf-8")) == (revision, down_revision)
            ):
                continue
            if moved is not None:
                errors.append(
                    f"{path} was renamed to {moved} — revision {revision!r} is already on "
                    f"{base}, and deployed databases record it by id, not by filename."
                )
            else:
                errors.append(
                    f"{path} was deleted — revision {revision!r} is already on {base}. "
                    f"A database stamped at it can no longer be upgraded or downgraded."
                )
            continue

        now_revision, now_down = _chain(path.read_text(encoding="utf-8"))
        if now_revision != revision:
            errors.append(
                f"{path} changed its `revision` {revision!r} -> {now_revision!r}. "
                f"Deployed databases hold {revision!r} in `alembic_version`; renaming it "
                f"orphans them."
            )
        if now_down != down_revision:
            errors.append(
                f"{path} changed its `down_revision` {down_revision!r} -> {now_down!r}. "
                f"Re-parenting a landed migration re-orders history: a database already "
                f"stamped past it silently skips whatever was inserted below. Re-point "
                f"YOUR branch's migration at the current head instead."
            )

    if errors:
        print(f"migration append-only check FAILED against {base} (§10.1):")
        for error in errors:
            print(f"  {error}")
        print(
            "\nMigrations on main are append-only. A forked history is fixed in the "
            "branch that has\nnot landed yet — set its `down_revision` to the current "
            "head and leave every other file\nalone. Timestamps do not order the chain; "
            "`down_revision` does, so a lower id may run last."
        )
        return 1

    print(f"migration append-only check passed ({len(landed)} landed migrations, vs {base}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
