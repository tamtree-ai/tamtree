"""The traceability meta-test (T2.5, DoD-6).

Adding a threat row without its test fails the build; deleting a test breaks
traceability loudly instead of quietly. Without this, a security suite decays
into whichever tests nobody happened to delete.

Divergence from the plan's "backend STs live in one place", flagged rather than
silent: ST-3 and ST-12 exercise the *server* (expression scope, HTTP endpoint)
and need the app fixtures, so they stay in `packages/server/tests/` and are found
by id here. Physical co-location would have meant duplicating fixtures; the
guarantee that matters — every control has a live test, and it cannot vanish
unnoticed — is what this enforces.
"""

import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.code_security

_REPO_ROOT = Path(__file__).resolve().parents[4]
_INDEX = Path(__file__).parent / "ST-INDEX.md"

#: Controls whose phase hasn't been built yet. Now empty: every ST-1…ST-14 has a
#: live test. Keep it here (not deleted) so a future phase can stage a new
#: control the same way — a pending ST must never be simply dropped.
PENDING_STS: set[str] = set()

_ROW = re.compile(r"^\|\s*(ST-\d+)\s*\|", re.MULTILINE)
_TEST_NAME = re.compile(r"^\s*(?:async\s+)?def\s+(test_st_(\d+)\w*)", re.MULTILINE)


def _declared_sts() -> set[str]:
    return set(_ROW.findall(_INDEX.read_text()))


def _tested_sts() -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for path in _REPO_ROOT.glob("packages/*/tests/**/test_*.py"):
        for name, number in _TEST_NAME.findall(path.read_text()):
            found.setdefault(f"ST-{number}", []).append(f"{path.name}::{name}")
    return found


def test_the_index_is_readable_and_not_empty() -> None:
    # Guards the two regexes above: a reformatted table that stops matching
    # would otherwise make every assertion below vacuously true.
    declared = _declared_sts()
    assert len(declared) >= 14, f"only found {sorted(declared)} in {_INDEX.name}"


def test_every_declared_st_has_a_test() -> None:
    tested = _tested_sts()
    missing = sorted(st for st in _declared_sts() - PENDING_STS if st not in tested)
    assert not missing, (
        f"{missing} are declared in {_INDEX.name} with no matching test. "
        "Add the test — do not remove the row."
    )


def test_no_test_claims_an_undeclared_st() -> None:
    undeclared = sorted(set(_tested_sts()) - _declared_sts())
    assert not undeclared, (
        f"{undeclared} have tests but no row in {_INDEX.name}. Document the control it proves."
    )


def test_pending_sts_are_still_declared() -> None:
    # A phase-3 control must not be dropped from the index just because it is
    # not built yet; that is how a threat quietly stops being tracked.
    assert _declared_sts() >= PENDING_STS


def test_landed_sts_are_not_marked_pending() -> None:
    tested = set(_tested_sts())
    assert not (PENDING_STS & tested), (
        f"{sorted(PENDING_STS & tested)} now have tests — remove them from PENDING_STS."
    )
