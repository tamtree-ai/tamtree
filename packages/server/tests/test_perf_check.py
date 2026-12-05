"""`scripts/perf_check.py`: how a plan is judged, and that every check's SQL
still builds from the code it names."""

import importlib.util
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

_SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "perf_check.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("_perf_check", _SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses resolve annotations through it
    spec.loader.exec_module(module)
    return module


perf = _load()


def _plan(*nodes: dict[str, Any], hit: int = 10, read: int = 0) -> list[dict[str, Any]]:
    return [
        {
            "Plan": {
                "Node Type": "Limit",
                "Shared Hit Blocks": hit,
                "Shared Read Blocks": read,
                "Plans": list(nodes),
            },
            "Execution Time": 1.5,
        }
    ]


def _check(**kw: Any) -> Any:
    base: dict[str, Any] = {
        "name": "c",
        "sql": lambda: "SELECT 1",
        "params": lambda c: {},
        "workspace": lambda c: perf.ws(1),
        "max_buffers": 100,
    }
    return perf.Check(**(base | kw))


SEQ_RUNS = {"Node Type": "Seq Scan", "Relation Name": "runs"}


def test_a_seq_scan_of_a_large_relation_fails() -> None:
    result = perf.judge(_check(), _plan(SEQ_RUNS), {"runs": 50_000}, strict=False)
    assert result.verdict == "FAIL"
    assert result.reasons == ["seq scan of runs"]


def test_a_seq_scan_of_a_small_relation_passes() -> None:
    # An empty partition, or a lookup table: sequential is the right plan.
    result = perf.judge(_check(), _plan(SEQ_RUNS), {"runs": 3}, strict=False)
    assert result.verdict == "PASS"


def test_a_nested_seq_scan_is_found() -> None:
    nested = {"Node Type": "Nested Loop", "Plans": [{"Node Type": "Append", "Plans": [SEQ_RUNS]}]}
    assert perf.seq_scanned(_plan(nested)) == {"runs"}


def test_buffers_over_budget_fail() -> None:
    result = perf.judge(_check(max_buffers=100), _plan(hit=90, read=20), {}, strict=False)
    assert result.verdict == "FAIL"
    assert result.buffers == 110


def test_a_known_issue_is_reported_but_does_not_fail_unless_strict() -> None:
    check = _check(known="runs-seek")
    assert perf.judge(check, _plan(hit=500), {}, strict=False).verdict == "KNOWN runs-seek"
    assert perf.judge(check, _plan(hit=500), {}, strict=True).verdict == "FAIL"


def test_a_fixed_known_issue_says_so() -> None:
    result = perf.judge(_check(known="runs-seek"), _plan(hit=5), {}, strict=False)
    assert result.verdict == "NOW PASSES"
    assert perf.report([result]) == 0


def test_a_plan_only_check_is_judged_on_shape_alone() -> None:
    result = perf.judge(_check(execute=False, max_buffers=0), _plan(hit=999), {}, strict=False)
    assert result.verdict == "PASS"
    assert result.buffers is None


def test_every_check_builds_its_sql_from_the_code() -> None:
    """A renamed constant or a changed signature breaks here, not on the next
    manual perf run."""
    ctx = perf.Ctx(tenants=10, end_users=10, small_run_id=perf.ws(9))
    for check in perf.CHECKS:
        sql = check.sql()
        assert sql.strip(), check.name
        for name in check.params(ctx):
            assert f":{name}" in sql, f"{check.name}: :{name} not in its SQL"
