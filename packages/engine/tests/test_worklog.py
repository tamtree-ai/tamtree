"""T2.3 — the worker log stops screaming, and starts correlating.

The failure mode being fixed: one tenant's run hits an unapplied migration and
the worker log fills with three ~100-line tracebacks, which reads as "the
worker is broken". After this, that run is one WARNING line — and the lines
around it say which run they belong to.
"""

import asyncio
import logging

import pytest
from tamtree_engine.worklog import (
    ClassifiedFailureFilter,
    RunContextFilter,
    bind_run_context,
    install_worker_log_hygiene,
    is_classified,
)
from tamtree_kernel.errors import RunError
from temporalio.exceptions import ActivityError, ApplicationError


def _record(
    exc: BaseException | None = None, msg: str = "Completing activity as failed"
) -> logging.LogRecord:
    return logging.LogRecord(
        name="temporalio.activity",
        level=logging.WARNING,
        pathname=__file__,
        lineno=1,
        msg=msg,
        args=(),
        exc_info=(type(exc), exc, exc.__traceback__) if exc is not None else None,
    )


def _classified(code: str = "platform.schema_drift") -> ApplicationError:
    error = RunError.sanitized(code)
    return ApplicationError(error.message, error, type=code, non_retryable=True)


# -- recognizing our own failures ---------------------------------------------


def test_a_boundary_typed_failure_is_recognized() -> None:
    assert is_classified(_classified())
    assert is_classified(_classified("workflow.missing_agent_root"))


def test_recognition_walks_the_temporal_cause_chain() -> None:
    wrapped = ActivityError(
        "Activity task failed",
        scheduled_event_id=1,
        started_event_id=2,
        identity="worker",
        activity_type="run_crew_segment",
        activity_id="1",
        retry_state=None,
    )
    wrapped.__cause__ = _classified()
    assert is_classified(wrapped)


def test_an_untyped_failure_is_not_ours() -> None:
    assert not is_classified(RuntimeError("boom"))
    assert not is_classified(ApplicationError("no type"))
    assert not is_classified(None)


def test_an_unrelated_application_error_type_is_not_silenced() -> None:
    """`WorkspaceBusyError` is a deliberate business failure, not a taxonomy
    code — the filter must not treat every typed error as already handled."""
    assert not is_classified(ApplicationError("busy", type="WorkspaceBusyError"))


def test_a_cycle_in_the_chain_terminates() -> None:
    first, second = RuntimeError("a"), RuntimeError("b")
    first.__cause__, second.__cause__ = second, first
    assert not is_classified(first)


# -- demotion (G5) ------------------------------------------------------------


def test_a_classified_failure_is_demoted_out_of_a_default_log() -> None:
    record = _record(_classified())
    assert ClassifiedFailureFilter().filter(record) is False  # dropped at INFO/WARNING
    assert record.levelno == logging.DEBUG


def test_the_traceback_is_dropped_when_debug_is_off() -> None:
    record = _record(_classified())
    ClassifiedFailureFilter().filter(record)
    assert record.exc_info is None


def test_at_debug_the_temporal_view_comes_back(monkeypatch: pytest.MonkeyPatch) -> None:
    """An operator who asked for DEBUG asked for everything."""
    root = logging.getLogger()
    previous = root.level
    root.setLevel(logging.DEBUG)
    try:
        record = _record(_classified())
        assert ClassifiedFailureFilter().filter(record) is True
        assert record.levelno == logging.DEBUG
        assert record.exc_info is not None
    finally:
        root.setLevel(previous)


def test_an_unclassified_escape_stays_loud() -> None:
    """The canary: after T1.3 this should not happen, so it must not be quiet
    when it does."""
    record = _record(RuntimeError("something the boundary missed"))
    assert ClassifiedFailureFilter().filter(record) is True
    assert record.levelno == logging.WARNING


def test_a_record_without_an_exception_is_untouched() -> None:
    record = _record(None, msg="Activity completed")
    assert ClassifiedFailureFilter().filter(record) is True
    assert record.levelno == logging.WARNING


# -- correlation --------------------------------------------------------------


def test_lines_inside_the_scope_carry_the_coordinates() -> None:
    filt = RunContextFilter()
    with bind_run_context(workspace="ws-1", run="run-1", activity="run_crew_segment"):
        record = _record(msg="resolving agent")
        assert filt.filter(record) is True
        assert "ws=" not in record.getMessage()  # the keys are what we bound
        assert "workspace=ws-1" in record.getMessage()
        assert "run=run-1" in record.getMessage()
        assert record.workspace == "ws-1"  # type: ignore[attr-defined]


def test_lines_outside_the_scope_are_untouched() -> None:
    record = _record(msg="unrelated")
    assert RunContextFilter().filter(record) is True
    assert record.getMessage() == "unrelated"


def test_the_boundarys_own_line_is_not_double_stamped() -> None:
    """It already spells out the coordinates; appending them again would make
    the one line operators grep the noisiest one."""
    filt = RunContextFilter()
    with bind_run_context(workspace="ws-1", run="run-1"):
        record = _record(msg="run activity failed code=x run=run-1")
        filt.filter(record)
        assert record.getMessage().count("run=run-1") == 1


def test_nested_binds_merge_and_unwind() -> None:
    filt = RunContextFilter()
    with bind_run_context(workspace="ws-1"):
        with bind_run_context(run="run-1"):
            inner = _record(msg="inner")
            filt.filter(inner)
            assert "workspace=ws-1" in inner.getMessage()
            assert "run=run-1" in inner.getMessage()
        outer = _record(msg="outer")
        filt.filter(outer)
        assert "run=" not in outer.getMessage()


def test_none_coordinates_are_not_bound() -> None:
    """A payload with no run id should not produce `run=None` on every line."""
    filt = RunContextFilter()
    with bind_run_context(workspace="ws-1", run=None):
        record = _record(msg="x")
        filt.filter(record)
        assert "run=" not in record.getMessage()


async def test_concurrent_activities_do_not_cross_contaminate() -> None:
    """Activities share a worker; a leaked binding would attribute one
    tenant's log lines to another."""
    filt = RunContextFilter()
    seen: dict[str, str] = {}

    async def activity(run_id: str, delay: float) -> None:
        with bind_run_context(run=run_id):
            await asyncio.sleep(delay)
            record = _record(msg="working")
            filt.filter(record)
            seen[run_id] = record.getMessage()

    await asyncio.gather(activity("run-a", 0.02), activity("run-b", 0.01))
    assert "run=run-a" in seen["run-a"] and "run-b" not in seen["run-a"]
    assert "run=run-b" in seen["run-b"] and "run-a" not in seen["run-b"]


# -- installation -------------------------------------------------------------


def test_installation_is_idempotent() -> None:
    install_worker_log_hygiene()
    install_worker_log_hygiene()
    activity_logger = logging.getLogger("temporalio.activity")
    assert sum(isinstance(f, ClassifiedFailureFilter) for f in activity_logger.filters) == 1
    assert sum(isinstance(f, RunContextFilter) for f in logging.getLogger().filters) == 1
