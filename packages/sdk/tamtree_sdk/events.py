"""§17.4 Run events (SSE contract; discriminated on `event`).

Delivery split (§6.10): `TokenEvent` rides the best-effort pub/sub channel and
is excluded from replay guarantees; every other event rides the Redis Stream
with `Last-Event-ID` replay. `seq` is monotonic per run across the lifecycle
stream only.
"""

from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, TypeAdapter


class _Base(BaseModel):
    event: str
    run_id: str
    seq: int
    ts: datetime


class TokenEvent(_Base):
    event: Literal["token"] = "token"
    step_id: str
    delta: str


class StepStartEvent(_Base):
    event: Literal["step_start"] = "step_start"
    step_id: str
    node_id: str | None
    node_type: str
    iteration: int | None


class StepCompleteEvent(_Base):
    event: Literal["step_complete"] = "step_complete"
    step_id: str
    status: str
    duration_ms: int
    output_ref: str | None
    tokens_in: int
    tokens_out: int
    cost_usd: float


class ThinkEvent(_Base):
    event: Literal["think"] = "think"
    iteration: int
    summary: str


class ActEvent(_Base):
    event: Literal["act"] = "act"
    iteration: int
    act_type: Literal["tool", "delegate"]
    target: str


class ObserveEvent(_Base):
    event: Literal["observe"] = "observe"
    iteration: int
    summary: str


class AwaitingHumanEvent(_Base):
    event: Literal["awaiting_human"] = "awaiting_human"
    kind: Literal["input", "approval"]
    prompt: str
    payload: dict[str, Any] | None


class HumanMessageEvent(_Base):
    event: Literal["human_message"] = "human_message"
    content: str


class GuardrailEvent(_Base):
    event: Literal["guardrail"] = "guardrail"
    rule: str
    action: str
    detail: str | None


class UsageEvent(_Base):
    event: Literal["usage"] = "usage"
    tokens_in: int  # cumulative
    tokens_out: int  # cumulative
    cost_usd: float  # cumulative


class RunCompleteEvent(_Base):
    event: Literal["run_complete"] = "run_complete"
    status: str
    output_ref: str | None
    duration_ms: int
    total_cost_usd: float


class RunFailedEvent(_Base):
    event: Literal["run_failed"] = "run_failed"
    error_code: str
    message: str


RunEvent = Annotated[
    TokenEvent
    | StepStartEvent
    | StepCompleteEvent
    | ThinkEvent
    | ActEvent
    | ObserveEvent
    | AwaitingHumanEvent
    | HumanMessageEvent
    | GuardrailEvent
    | UsageEvent
    | RunCompleteEvent
    | RunFailedEvent,
    Field(discriminator="event"),
]

run_event_adapter: TypeAdapter[RunEvent] = TypeAdapter(RunEvent)
