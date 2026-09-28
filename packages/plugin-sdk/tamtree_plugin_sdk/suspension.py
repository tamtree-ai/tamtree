"""§17.13 step suspension — a step that waits for something outside Tamtree.

Some steps cannot finish inside one activity: a long job in the user's own
cloud that calls back when it is done, a Durable Function that answers `202`
and a status URL, a person who will click a link tomorrow. Holding an activity
open for that would hold a worker slot and a heartbeat for hours, so the step
**suspends** instead (ADR draft `04-adr-step-suspension.md`, D-CF8):

1. The node asks for a resume URL, `await ctx.prepare_resume(max_wait_s=…)`,
   and hands it to whatever will call back (the Cloud Function envelope's
   `callback.url`).
2. It calls `ctx.suspend(CallbackWait(handle=…), state={…})` or
   `ctx.suspend(PollWait(max_wait_s=…), state={…})`. That raises
   `StepSuspended`, and the activity returns. The **workflow** does the
   waiting — a durable signal wait, or a loop of durable timers — at no compute
   cost however long it takes.
3. When the callback arrives, a fresh activity calls the node's optional
   `resume(ctx, event)`; each poll tick calls its optional `poll(ctx)`. Inside
   either, `ctx.state()` returns the `state` dict the node suspended with.

`StepSuspended` is a `BaseException` on purpose: a node's own
`except Exception` cannot swallow it, and the activity error boundary (which
catches only `Exception`) lets it through untouched to the handler that turns
it into a suspended step.

**Suspend outside any `asyncio.TaskGroup`.** Raised inside one, it arrives
wrapped in a `BaseExceptionGroup`, and the step fails instead of suspending.
One suspension belongs to one step; a node that fans out per item suspends once,
after its gather.

The planning spec is the `2026-09-28-cloud-functions` subproject's `02-spec.md`
§5 until §17.13 is made normative.
"""

import json
from datetime import datetime
from typing import TYPE_CHECKING, Any, Final, Literal, NoReturn, Protocol, runtime_checkable

from pydantic import BaseModel, ConfigDict, Field, model_validator

from tamtree_plugin_sdk.items import Item

if TYPE_CHECKING:
    from tamtree_plugin_sdk.context import ExecutionContext

__all__ = [
    "STATE_MAX_BYTES",
    "CallbackWait",
    "PollOutcome",
    "PollWait",
    "PollingNode",
    "ResumableNode",
    "ResumeEvent",
    "ResumeHandle",
    "StepSuspended",
    "SuspensionStateTooLarge",
    "can_poll",
    "can_resume",
    "raise_suspended",
]

# `state` is a handle — a job id, a status URL, a cursor — not a payload. It
# rides in a database row the resume path reads back, so a result belongs in the
# object store (the envelope's `data_urls.out`), never here.
STATE_MAX_BYTES: Final = 64 * 1024


class ResumeHandle(BaseModel):
    """What `ctx.prepare_resume` returns. `url` is a **bearer capability**:
    anyone holding it can resume the step once, so it goes to the one party
    that should call back and never into a log. `token_id` is safe to log."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    token_id: str
    url: str
    expires_at: datetime


class CallbackWait(BaseModel):
    """Wait for a POST to `handle.url`, until `handle.expires_at`."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: Literal["callback"] = "callback"
    handle: ResumeHandle


class PollWait(BaseModel):
    """Call the node's `poll(ctx)` on a growing interval until it reports
    done or `max_wait_s` passes. The interval starts at `first_after_s` and
    grows by half each time, capped so one step polls at most about 1,000 times."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: Literal["poll"] = "poll"
    first_after_s: float = Field(default=5.0, gt=0)
    max_wait_s: float = Field(gt=0)


class ResumeEvent(BaseModel):
    """The callback that resumed a step, as `resume(ctx, event)` receives it.
    `headers` keeps only `webhook-*` and `content-*`; auth headers never
    reach a node. `signature_verified` is true only when a Standard Webhooks
    signature was present and checked against the connection's secret."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    body: bytes
    content_type: str | None = None
    headers: dict[str, str] = Field(default_factory=dict)
    signature_verified: bool = False
    received_at: datetime


class PollOutcome(BaseModel):
    """What `poll(ctx)` answers: done with the step's output, or not yet.
    `retry_after_s` (a provider's `Retry-After`) is honoured as a floor on
    the next interval, never as a way to poll faster than the schedule."""

    model_config = ConfigDict(extra="forbid")

    done: bool
    output: dict[str, list[Item]] | None = None
    retry_after_s: float | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _output_iff_done(self) -> "PollOutcome":
        if self.done and self.output is None:
            raise ValueError("a done PollOutcome carries the step's output")
        if not self.done and self.output is not None:
            raise ValueError("a pending PollOutcome carries no output")
        return self


class StepSuspended(BaseException):
    """Raised by `ctx.suspend`. Never raise or catch it in a node."""

    def __init__(self, how: CallbackWait | PollWait, state: dict[str, Any]) -> None:
        super().__init__(f"step suspended ({how.kind})")
        self.how = how
        self.state = state


class SuspensionStateTooLarge(ValueError):
    """`state` passed to `ctx.suspend` is over `STATE_MAX_BYTES` once
    serialised, or is not JSON. A node bug, so no retry will fix it."""


def raise_suspended(how: CallbackWait | PollWait, state: dict[str, Any]) -> NoReturn:
    """The body of every `ExecutionContext.suspend`: check `state`, then raise.
    Shared so the engine's context and the test doubles cannot disagree on what
    a node may suspend with."""
    try:
        size = len(json.dumps(state, separators=(",", ":")).encode())
    except (TypeError, ValueError) as error:
        raise SuspensionStateTooLarge(f"suspension state is not JSON: {error}") from error
    if size > STATE_MAX_BYTES:
        raise SuspensionStateTooLarge(
            f"suspension state is {size} bytes; the limit is {STATE_MAX_BYTES}."
            " Keep a handle here and put the payload in the object store."
        )
    raise StepSuspended(how, dict(state))


@runtime_checkable
class ResumableNode(Protocol):
    """A node that can finish after `suspend(CallbackWait)`. `resume` reads
    the stored callback and turns it into items; it must never call out again,
    because the platform may retry it."""

    async def resume(
        self, ctx: "ExecutionContext", event: ResumeEvent
    ) -> dict[str, list[Item]]: ...


@runtime_checkable
class PollingNode(Protocol):
    """A node that can finish after `suspend(PollWait)`. `poll` makes one
    short status check per tick."""

    async def poll(self, ctx: "ExecutionContext") -> PollOutcome: ...


def can_resume(node: object) -> bool:
    """Whether `node` (a class or an instance) implements `resume`. The
    registry records this so a node that suspends for a callback it cannot
    finish fails fast (`platform.worker_misconfigured`)."""
    return callable(getattr(node, "resume", None))


def can_poll(node: object) -> bool:
    """Whether `node` (a class or an instance) implements `poll`."""
    return callable(getattr(node, "poll", None))
