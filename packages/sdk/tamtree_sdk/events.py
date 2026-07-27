"""§17.4 Run events (SSE contract; discriminated on `event`).

Delivery split (§6.10): `TokenEvent` rides the best-effort pub/sub channel and
is excluded from replay guarantees; every other event rides the Redis Stream
with `Last-Event-ID` replay. `seq` is monotonic per run across the lifecycle
stream only.
"""

from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, TypeAdapter

#: The `step_id` a crew segment's events carry. A crew segment is one agent
#: loop, not a graph node: it records no `StepRecord`, so nothing downstream may
#: assume a step exists for it (OB-T3's span parentage turns on exactly this).
#: Defined beside the vocabulary that carries it so the producer
#: (`packages/ai`) and its consumers agree on one spelling.
CREW_STEP_ID = "crew"


class _Base(BaseModel):
    event: str
    run_id: str
    seq: int
    ts: datetime


class TokenEvent(_Base):
    event: Literal["token"] = "token"
    step_id: str
    delta: str
    # CW5: the crew member this event is attributed to (`None` = the lead).
    # Additive; existing consumers ignore it.
    member: str | None = None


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
    # CW5: attributed member (`None` = the lead). Additive.
    member: str | None = None


class ActEvent(_Base):
    event: Literal["act"] = "act"
    iteration: int
    act_type: Literal["tool", "delegate"]
    target: str


class ObserveEvent(_Base):
    event: Literal["observe"] = "observe"
    iteration: int
    summary: str
    # CW5: attributed member (`None` = the lead). A member's returned result
    # (the `task` tool result) carries the member's name. Additive.
    member: str | None = None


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
    # CW7 (§14.1): set when an async-tier `retract_and_regenerate` fires — the
    # step whose already-streamed content must be retracted on the chat
    # surface. Additive; `None` for every other guardrail decision.
    retracted_step_id: str | None = None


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


class LlmCallEvent(_Base):
    """OB-T2: one completed model call inside an agent step.

    Emitted **only when the workspace has prompt capture on** — an existing
    consumer that predates this type therefore never sees it in the default
    configuration. `payload_ref` points at the object-store body holding the
    messages and completion; the row itself stays slim so the trace table does
    not carry model output twice.
    """

    event: Literal["llm_call"] = "llm_call"
    step_id: str
    iteration: int
    member: str | None = None
    model: str
    provider: str
    tokens_in: int
    tokens_out: int
    cost_usd: float
    duration_ms: int
    payload_ref: str | None = None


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
    | RunFailedEvent
    # Additive (OB-T2): new types go at the end of the union so an older
    # consumer's payloads keep parsing unchanged.
    | LlmCallEvent,
    Field(discriminator="event"),
]

run_event_adapter: TypeAdapter[RunEvent] = TypeAdapter(RunEvent)
