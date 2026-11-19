"""`scripts/deps_audit.py` — the S4/SEC4 dependency gate's acceptance logic.

The network half (pip-audit, pnpm audit) is exercised by `make deps-audit`;
these pin down what the gate *decides*, because a gate that silently accepts
is worse than none: it reads as green.
"""

from __future__ import annotations

import datetime as dt
import importlib.util
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

_SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "deps_audit.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("_deps_audit", _SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses resolve annotations through it
    spec.loader.exec_module(module)
    return module


audit = _load()
TODAY = dt.date(2026, 11, 18)


def _finding(package: str = "pillow", version: str = "12.3.0", id: str = "CVE-1", **kw: Any) -> Any:
    return audit.Finding(
        ecosystem=kw.pop("ecosystem", "python"), package=package, version=version, id=id, **kw
    )


def _entry(**kw: Any) -> Any:
    base = {
        "ecosystem": "python",
        "package": "pillow",
        "ids": ("*",),
        "reason": "unreachable",
        "expires": dt.date(2027, 1, 1),
    }
    return audit.IgnoreEntry(**{**base, **kw})


def test_an_unaccepted_advisory_fails() -> None:
    verdict = audit.evaluate([_finding()], [], TODAY)
    assert not verdict.ok
    assert [f.id for f in verdict.failures] == ["CVE-1"]


def test_a_wildcard_entry_accepts_every_advisory_on_its_package() -> None:
    verdict = audit.evaluate([_finding(id="A"), _finding(id="B")], [_entry()], TODAY)
    assert verdict.ok and not verdict.stale


def test_an_expired_entry_fails_the_gate_even_though_it_would_match() -> None:
    """Acceptance is a decision to re-make, not a permanent silence."""
    verdict = audit.evaluate([_finding()], [_entry(expires=dt.date(2026, 11, 17))], TODAY)
    assert not verdict.ok
    assert len(verdict.expired) == 1
    assert [f.id for f in verdict.failures] == ["CVE-1"]


def test_an_entry_expiring_today_still_holds() -> None:
    assert audit.evaluate([_finding()], [_entry(expires=TODAY)], TODAY).ok


def test_a_version_pinned_entry_lapses_when_the_package_moves() -> None:
    """A bump is judged afresh rather than inheriting the old reasoning."""
    entry = _entry(version="12.3.0")
    assert audit.evaluate([_finding(version="12.3.0")], [entry], TODAY).ok
    assert not audit.evaluate([_finding(version="12.4.0")], [_entry(version="12.3.0")], TODAY).ok


def test_ids_match_the_advisory_or_any_alias() -> None:
    entry = _entry(package="litellm", ids=("GHSA-x",))
    by_alias = _finding(package="litellm", id="PYSEC-9", aliases=("GHSA-x",))
    other = _finding(package="litellm", id="PYSEC-10")
    verdict = audit.evaluate([by_alias, other], [entry], TODAY)
    assert [f.id for f in verdict.failures] == ["PYSEC-10"]


def test_package_names_compare_normalised_and_per_ecosystem() -> None:
    entry = _entry(package="Langgraph_SDK")
    assert audit.evaluate([_finding(package="langgraph-sdk")], [entry], TODAY).ok
    npm = _finding(package="pillow", ecosystem="npm")
    assert not audit.evaluate([npm], [_entry()], TODAY).ok


def test_an_entry_that_matches_nothing_is_reported_stale_but_does_not_fail() -> None:
    verdict = audit.evaluate([], [_entry()], TODAY)
    assert verdict.ok
    assert len(verdict.stale) == 1


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ('[[python]]\nids=["*"]\nreason="r"\nexpires=2027-01-01\n', "`package`"),
        ('[[python]]\npackage="p"\nids=["*"]\nexpires=2027-01-01\n', "`reason`"),
        ('[[python]]\npackage="p"\nids=["*"]\nreason="r"\n', "`expires`"),
        ('[[python]]\npackage="p"\nids=["*"]\nreason="r"\nexpires="2027-01-01"\n', "`expires`"),
        ('[[python]]\npackage="p"\nids=[]\nreason="r"\nexpires=2027-01-01\n', "`ids`"),
    ],
)
def test_a_malformed_entry_is_refused_not_skipped(tmp_path: Path, body: str, message: str) -> None:
    path = tmp_path / "ignore.toml"
    path.write_text(body)
    with pytest.raises(ValueError, match=message):
        audit.load_ignores(path)


def test_the_shipped_ignore_file_is_well_formed_and_bounded() -> None:
    """Every acceptance carries a reason and expires within ~six months of
    being written — a far-future date would be a permanent silence again."""
    entries = audit.load_ignores(_SCRIPT.parents[1] / "security" / "audit-ignore.toml")
    assert entries
    for entry in entries:
        assert len(entry.reason) > 40, entry.label()
        assert entry.expires <= dt.date(2027, 5, 18), entry.label()


def test_pnpm_audit_parsing_gates_high_and_critical_only() -> None:
    doc = {
        "advisories": {
            "1": {
                "id": 1,
                "github_advisory_id": "GHSA-a",
                "module_name": "markdown-it",
                "severity": "high",
                "patched_versions": ">=14.3.3",
                "findings": [{"version": "14.1.0"}],
            },
            "2": {
                "id": 2,
                "github_advisory_id": "GHSA-b",
                "module_name": "x",
                "severity": "moderate",
                "findings": [{"version": "1.0.0"}],
            },
        }
    }
    findings = audit.parse_pnpm_audit(doc)
    assert [(f.ecosystem, f.package, f.id) for f in findings] == [("npm", "markdown-it", "GHSA-a")]


def test_pip_audit_parsing_keeps_aliases() -> None:
    doc = {
        "dependencies": [
            {
                "name": "pypdf",
                "version": "6.19.0",
                "vulns": [{"id": "PYSEC-1", "aliases": ["CVE-9"], "fix_versions": ["6.21.4"]}],
            },
            {"name": "clean", "version": "1.0", "vulns": []},
        ]
    }
    (finding,) = audit.parse_pip_audit(doc)
    assert (finding.package, finding.id, finding.aliases) == ("pypdf", "PYSEC-1", ("CVE-9",))
