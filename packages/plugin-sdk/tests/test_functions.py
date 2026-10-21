"""§17.13 `tamtree_plugin_sdk.functions` — the rules the models carry themselves.

Save-time validation trusts `ProviderLimits`, the node trusts `PollStatus`, and
the user's fix depends on `FunctionTrustError.missing`, so each refuses the
shape that would make its reader wrong rather than leaving it to a caller.
"""

import pytest
from pydantic import ValidationError
from tamtree_plugin_sdk import (
    SYNC_CEILING_S,
    EnvelopeFinding,
    EnvelopeRequest,
    EnvelopeResponse,
    FunctionReply,
    FunctionTrustError,
    Invocation,
    PollStatus,
    ProviderLimits,
)


def _limits(**overrides: object) -> ProviderLimits:
    values: dict[str, object] = {
        "sync_max_s": 300,
        "request_max_bytes": 1024,
        "reply_max_bytes": 1024,
        "wait_modes": frozenset({"result"}),
    }
    values.update(overrides)
    return ProviderLimits.model_validate(values)


def test_the_sync_ceiling_is_five_minutes() -> None:
    """Below AWS's 350 s idle-TCP drop, which is the whole reason it exists."""
    assert SYNC_CEILING_S == 300


def test_a_provider_may_lower_the_sync_ceiling_but_never_raise_it() -> None:
    assert _limits(sync_max_s=230).sync_max_s == 230
    with pytest.raises(ValidationError):
        _limits(sync_max_s=SYNC_CEILING_S + 1)


def test_every_provider_supports_a_sync_result() -> None:
    with pytest.raises(ValidationError, match="result"):
        _limits(wait_modes=frozenset({"callback"}))


def test_an_invocation_cannot_wait_longer_than_the_ceiling() -> None:
    with pytest.raises(ValidationError):
        Invocation(body=b"{}", idempotency_key="k", wait="result", timeout_s=301)


def test_a_finished_poll_carries_its_reply() -> None:
    with pytest.raises(ValidationError, match="reply"):
        PollStatus(done=True)
    assert PollStatus(done=False).reply is None
    reply = FunctionReply(status="ok", body=b"{}")
    assert PollStatus(done=True, reply=reply).reply == reply


def test_a_trust_error_names_what_is_missing() -> None:
    with pytest.raises(ValueError, match="missing"):
        FunctionTrustError("refused", missing="")
    assert FunctionTrustError("refused", missing="sts:ExternalId").missing == "sts:ExternalId"


def test_the_envelope_item_speaks_json_on_the_wire() -> None:
    """`json` is the wire key, as it is for `Item` (§17.1)."""
    request = EnvelopeRequest.model_validate(
        {
            "items": [{"json": {"order_id": 17}}],
            "run": {
                "run_id": "r1",
                "step_id": "s1",
                "attempt": 1,
                "mode": "live",
                "workspace_id": "ws_a",
            },
            "idempotency_key": "k",
        }
    )
    dumped = request.model_dump(mode="json", by_alias=True, exclude_none=True)
    assert dumped["v"] == 1
    assert dumped["items"] == [{"json": {"order_id": 17}}]


def test_the_envelope_request_refuses_an_unknown_field() -> None:
    """Append-only under `v: 1` means Tamtree adds fields deliberately, never by
    accident — a typo in the node would otherwise ship as a new wire field."""
    with pytest.raises(ValidationError):
        EnvelopeRequest.model_validate(
            {
                "items": [],
                "run": {
                    "run_id": "r1",
                    "step_id": "s1",
                    "attempt": 1,
                    "mode": "live",
                    "workspace_id": "ws_a",
                },
                "idempotency_key": "k",
                "callbak": {},
            }
        )


def test_a_function_may_answer_with_extra_diagnostics() -> None:
    reply = EnvelopeResponse.model_validate({"items": [], "duration_ms": 12})
    assert reply.items == []


def test_a_reply_error_is_structured() -> None:
    reply = EnvelopeResponse.model_validate({"error": {"message": "no such order"}})
    assert reply.error is not None
    assert reply.error.retryable is False


# -- 2.7.0: findings ------------------------------------------------------------


def test_a_finding_reads_its_locators() -> None:
    finding = EnvelopeFinding.model_validate(
        {
            "level": "error",
            "message": "june's face leaves the safe area",
            "check": "faces-safe",
            "path": "items[0].json.skit.beats[10]",
            "at": {"frame": 940},
        }
    )
    assert (finding.level, finding.check, finding.at) == ("error", "faces-safe", {"frame": 940})


def test_a_finding_is_strict_about_its_level_and_keys() -> None:
    with pytest.raises(ValidationError):
        EnvelopeFinding.model_validate({"level": "fatal", "message": "m"})
    with pytest.raises(ValidationError):
        EnvelopeFinding.model_validate({"level": "info", "message": "m", "frame": 3})


def test_an_old_reply_without_findings_reads_as_before() -> None:
    response = EnvelopeResponse.model_validate({"items": [], "error": {"message": "no"}})
    assert response.findings == []
    assert "findings" not in response.model_fields_set
