"""§17.13 step suspension — the pieces both halves share (cloud-functions F2).

A suspended step is resumed across three processes: the worker that suspended
it, the public resume route that receives the callback (webhook role), and the
worker that finishes it. What they must agree on lives here, so none of them
spells it twice:

- **where** a callback body and a poll step's `state` are kept in the object
  store — refs, not payloads, through history (§6.2);
- **how** a callback is stored, so `finish_node` reads back exactly the
  `ResumeEvent` the route received;
- **the poll schedule**, a pure function the workflow replays.
"""

import base64
from datetime import datetime
from typing import Any

from tamtree_plugin_sdk.suspension import ResumeEvent

__all__ = [
    "POLL_GROWTH",
    "POLL_MIN_CAP_S",
    "next_poll_interval",
    "poll_state_key",
    "resume_event_from_doc",
    "resume_event_key",
    "resume_event_to_doc",
]

# The interval grows by half each tick and is capped at max(60 s,
# max_wait_s / 1000), which bounds one step to about 1,000 ticks: a 7-day poll
# adds ~6,000 history events, well inside Temporal's 50k limit.
POLL_GROWTH = 1.5
POLL_MIN_CAP_S = 60.0


def resume_event_key(workspace_id: str, run_id: str, token_id: str) -> str:
    """Where the resume route stores a callback (§5.6 step 5)."""
    return f"ws/{workspace_id}/resume/{run_id}/{token_id}.json"


def poll_state_key(workspace_id: str, run_id: str, step_path: str, attempt: int) -> str:
    """Where a poll step's `state` waits between ticks. A poll wait has no
    token row to hold it, and history is the wrong place: a status URL can
    carry a key (Azure's `statusQueryGetUri` does). Per attempt, so a retry's
    state never reads its predecessor's."""
    return f"ws/{workspace_id}/runs/{run_id}/steps/{step_path}/poll-state-{attempt}.json"


def resume_event_to_doc(event: ResumeEvent) -> dict[str, Any]:
    """JSON-safe form of a callback. The body is kept as base64 because a
    callback may be any bytes, not only UTF-8."""
    return {
        "body_b64": base64.b64encode(event.body).decode(),
        "content_type": event.content_type,
        "headers": dict(event.headers),
        "signature_verified": event.signature_verified,
        "received_at": event.received_at.isoformat(),
    }


def resume_event_from_doc(doc: dict[str, Any]) -> ResumeEvent:
    return ResumeEvent(
        body=base64.b64decode(doc["body_b64"]),
        content_type=doc.get("content_type"),
        headers=dict(doc.get("headers") or {}),
        signature_verified=bool(doc.get("signature_verified")),
        received_at=datetime.fromisoformat(doc["received_at"]),
    )


def next_poll_interval(
    current_s: float, *, max_wait_s: float, retry_after_s: float | None = None
) -> float:
    """The wait before the next poll tick: grown, capped, then floored by the
    provider's `Retry-After` — honoured as a floor, never as a way to poll
    faster than the schedule."""
    cap = max(POLL_MIN_CAP_S, max_wait_s / 1000)
    grown = min(current_s * POLL_GROWTH, cap)
    return max(grown, retry_after_s or 0.0)
