"""T2.3 — worker log hygiene: one line per fault, and every line correlated.

The incident that motivated this filled the worker log with three ~100-line
tracebacks for a single failed run, which read as "the worker is broken" when
in fact one tenant's run had hit an unapplied migration. Two sources fed that:

1. **temporalio's own activity logger** prints "Completing activity as failed"
   with the full traceback, at WARNING, once per attempt. For a failure the
   boundary already classified and reported, that record is pure duplication —
   so it is demoted to DEBUG. An *unclassified* escape stays loud, because
   after T1.3 it should not exist: it is the canary that the boundary missed a
   spot, and silencing it would hide exactly the thing worth knowing.

2. **No correlation on anything else.** One greppable line is not enough — the
   lines around it, emitted by the activity's own code, carried no run id at
   all. `bind_run_context` puts the coordinates in a contextvar and the filter
   appends them to every record emitted inside that scope, so a support ticket
   with a `ref=` resolves to a whole story rather than a single sentence. The
   same fields become OTel span attributes if tracing lands.

Both are logging *filters* rather than a formatter or a handler, so a
deployment keeps whatever log shape it already configured.
"""

import contextlib
import contextvars
import logging
from collections.abc import Iterator
from typing import Any

from tamtree_kernel.errors import ErrorCategory
from temporalio.exceptions import ApplicationError

__all__ = [
    "ClassifiedFailureFilter",
    "RunContextFilter",
    "bind_run_context",
    "install_worker_log_hygiene",
    "is_classified",
]

#: Loggers temporalio emits per-attempt activity failures on.
_TEMPORAL_LOGGERS = ("temporalio.activity", "temporalio.worker")

# `None` rather than `{}` as the default: a shared mutable default is one
# mutation away from leaking one tenant's coordinates into another's log line.
_context: contextvars.ContextVar[dict[str, str] | None] = contextvars.ContextVar(
    "tamtree_run_context", default=None
)


def is_classified(exc: BaseException | None) -> bool:
    """True when this failure already went through the error boundary.

    Recognized by the `ApplicationError.type` being a taxonomy code — the
    boundary is the only thing that sets one, so no other producer can
    accidentally silence itself.
    """
    seen: set[int] = set()
    cause: BaseException | None = exc
    while cause is not None and id(cause) not in seen:
        seen.add(id(cause))
        if isinstance(cause, ApplicationError) and cause.type:
            prefix = cause.type.split(".", 1)[0]
            if prefix in {category.value for category in ErrorCategory}:
                return True
        cause = getattr(cause, "cause", None) or cause.__cause__
    return False


@contextlib.contextmanager
def bind_run_context(**fields: str | int | None) -> Iterator[None]:
    """Bind run coordinates for the duration of a block.

    Nested binds merge rather than replace, and the token restores the outer
    scope on exit — activities run concurrently on one worker, so a leaked
    binding would attribute one tenant's log lines to another.
    """
    merged = dict(_context.get() or {})
    merged.update({key: str(value) for key, value in fields.items() if value is not None})
    token = _context.set(merged)
    try:
        yield
    finally:
        _context.reset(token)


class RunContextFilter(logging.Filter):
    """Append the bound run coordinates to every record inside the scope."""

    def filter(self, record: logging.LogRecord) -> bool:
        bound = _context.get()
        if not bound:
            return True
        for key, value in bound.items():
            setattr(record, key, value)
        if isinstance(record.msg, str) and "run=" not in record.msg:
            suffix = " ".join(f"{key}={value}" for key, value in bound.items())
            record.msg = f"{record.msg} [{suffix}]"
        return True


class ClassifiedFailureFilter(logging.Filter):
    """Demote temporalio's duplicate traceback for a classified failure.

    A demotion rather than a drop: an operator who turns the level down to
    DEBUG asked for everything, and should get temporalio's view too.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        exc = record.exc_info[1] if record.exc_info else None
        if not is_classified(exc):
            return True
        record.levelno = logging.DEBUG
        record.levelname = "DEBUG"
        record.exc_info = record.exc_info if _debug_enabled() else None
        # Filters run *after* the logger's own level check, so re-apply it —
        # otherwise a record demoted to DEBUG still reaches a NOTSET handler.
        return record.levelno >= logging.getLogger().getEffectiveLevel()


def _debug_enabled() -> bool:
    return logging.getLogger().getEffectiveLevel() <= logging.DEBUG


def install_worker_log_hygiene(*, loggers: tuple[str, ...] = _TEMPORAL_LOGGERS) -> None:
    """Wire both filters. Idempotent — a second call adds nothing."""
    context_filter: Any = RunContextFilter()
    root = logging.getLogger()
    if not any(isinstance(existing, RunContextFilter) for existing in root.filters):
        root.addFilter(context_filter)
    for name in loggers:
        logger = logging.getLogger(name)
        if not any(isinstance(existing, ClassifiedFailureFilter) for existing in logger.filters):
            logger.addFilter(ClassifiedFailureFilter())
        # The root filter only sees records that reach the root logger's own
        # handlers; a library logger with its own handler would bypass it.
        if not any(isinstance(existing, RunContextFilter) for existing in logger.filters):
            logger.addFilter(context_filter)
