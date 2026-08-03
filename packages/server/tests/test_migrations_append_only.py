"""The append-only gate itself, exercised against throwaway git repositories.

`test_migrations_linear.py` covers a forked history. This covers the repair
that fork invites: re-parenting a migration already on `main` so the chain
sorts by timestamp. That leaves a single head and a perfectly linear walk, so
every other gate passes — and every database already stamped past the
insertion point silently skips it.

A gate whose failure mode is *passing* has to be tested, or it can stop biting
without anything going red. So each case here builds a real repository with a
real `origin/main`, mutates it the way a branch would, and asserts on the exit
code.
"""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "check_migrations_append_only.py"
VERSIONS = Path("packages/server/tamtree_server/migrations/versions")

_REVISION = """\
revision = "{revision}"
down_revision = {down_revision}
branch_labels = None
depends_on = None


def upgrade() -> None: ...


def downgrade() -> None: ...
"""


def _write(repo: Path, revision: str, down_revision: str | None, slug: str = "x") -> Path:
    parent = "None" if down_revision is None else f'"{down_revision}"'
    path = repo / VERSIONS / f"{revision}_{slug}.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_REVISION.format(revision=revision, down_revision=parent))
    return path


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


def _check(repo: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(SCRIPT)], cwd=repo, capture_output=True, text=True)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A repo whose `origin/main` holds two landed migrations, 0084 -> B.

    `origin` is a second clone rather than a bare remote so the fixture reads
    the way the real thing works: a branch compared against a main it shares
    history with.
    """
    upstream = tmp_path / "upstream"
    upstream.mkdir()
    _git(upstream, "init", "-q", "-b", "main")
    _git(upstream, "config", "user.email", "t@t")
    _git(upstream, "config", "user.name", "t")
    _write(upstream, "0084", None, "policy_enabled")
    _write(upstream, "1785000200", "0084", "add_bar")
    _git(upstream, "add", "-A")
    _git(upstream, "commit", "-qm", "landed migrations")

    clone = tmp_path / "clone"
    subprocess.run(
        ["git", "clone", "-q", str(upstream), str(clone)], check=True, capture_output=True
    )
    _git(clone, "config", "user.email", "t@t")
    _git(clone, "config", "user.name", "t")
    return clone


def test_an_untouched_branch_passes(repo: Path) -> None:
    result = _check(repo)
    assert result.returncode == 0, result.stdout
    assert "passed" in result.stdout


def test_appending_a_migration_passes(repo: Path) -> None:
    """The supported fix for a fork: the new revision goes on top of the head,
    even though its timestamp is *lower* than the head's. `down_revision`
    orders the chain; the id never does."""
    _write(repo, "1785000100", "1785000200", "add_foo")

    result = _check(repo)
    assert result.returncode == 0, result.stdout


def test_reparenting_a_landed_migration_fails(repo: Path) -> None:
    """The silent case. Branch A sorts the chain by timestamp instead: it
    inserts itself below the landed B by re-pointing B's `down_revision`.
    Single head, linear walk, and a database stamped at B never runs A."""
    _write(repo, "1785000100", "0084", "add_foo")
    landed = repo / VERSIONS / "1785000200_add_bar.py"
    landed.write_text(
        landed.read_text().replace('down_revision = "0084"', 'down_revision = "1785000100"')
    )

    result = _check(repo)
    assert result.returncode == 1
    assert "changed its `down_revision`" in result.stdout
    assert "silently skips" in result.stdout


def test_changing_a_landed_revision_id_fails(repo: Path) -> None:
    landed = repo / VERSIONS / "1785000200_add_bar.py"
    landed.write_text(
        landed.read_text().replace('revision = "1785000200"', 'revision = "1785000999"')
    )

    result = _check(repo)
    assert result.returncode == 1
    assert "changed its `revision`" in result.stdout


def test_deleting_a_landed_migration_fails(repo: Path) -> None:
    (repo / VERSIONS / "1785000200_add_bar.py").unlink()

    result = _check(repo)
    assert result.returncode == 1
    assert "was deleted" in result.stdout


def test_renaming_a_landed_migration_reports_a_rename(repo: Path) -> None:
    """Reported as a rename, not as a deletion plus an unrelated addition —
    the remedy differs, and a wrong remedy is worse than a vague one."""
    versions = repo / VERSIONS
    shutil.move(versions / "1785000200_add_bar.py", versions / "1785000200_add_bar_renamed.py")

    result = _check(repo)
    assert result.returncode == 1
    assert "was renamed to" in result.stdout


def test_an_unresolvable_base_fails_rather_than_passing_quietly(repo: Path) -> None:
    """A gate that cannot find its baseline must go red. Passing would be the
    exact silent-success this whole check exists to remove — and a shallow CI
    checkout is the realistic way to get here."""
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--base", "origin/nope"],
        cwd=repo,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1
    assert "does not exist" in result.stderr
