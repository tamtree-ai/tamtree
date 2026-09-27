"""P7.1 `GuardrailRunner` semantics (WS4): default-on enrollment, rule
overrides, redact chaining, terminal short-circuit, tier selection, the
applied-action mapping, and the fail-open/fail-closed error policy."""

import asyncio
from typing import Any, ClassVar, Literal

from tamtree_kernel import GuardrailRule, GuardrailRunner
from tamtree_plugin_sdk import DetectorVerdict, GuardrailContext


def _ctx(direction: str = "in", **kwargs: Any) -> GuardrailContext:
    return GuardrailContext(workspace_id="ws-1", direction=direction, **kwargs)  # type: ignore[arg-type]


def _dets(*stubs: Any) -> dict[str, Any]:
    """Type-erased detector map: the stubs satisfy the runtime protocol
    (runtime_checkable checks attribute presence) but not mypy's ClassVar
    structural rules — deliberate for scriptable test doubles."""
    return {stub.name: stub for stub in stubs}


class _Stub:
    """Scriptable detector: returns the configured verdict, records calls."""

    def __init__(
        self,
        name: str,
        verdict: DetectorVerdict,
        *,
        passes: frozenset[str] = frozenset({"in", "out"}),
        tier: str = "inline",
        priority: int = 100,
    ) -> None:
        self.name = name
        self.passes = passes
        self.tier = tier
        self.priority = priority
        self.verdict = verdict
        self.calls: list[str] = []
        self.seen_config: dict[str, Any] | None = None

    async def check(self, text: str, ctx: GuardrailContext) -> DetectorVerdict:
        self.calls.append(text)
        self.seen_config = dict(ctx.config)
        return self.verdict


_ALLOW = DetectorVerdict(action="allow")


async def test_detectors_are_on_by_default_and_clean_allows_record_nothing() -> None:
    stub = _Stub("pii", _ALLOW)
    outcome = await GuardrailRunner(_dets(stub)).check("hello", tier="inline", ctx=_ctx())
    assert stub.calls == ["hello"]
    assert outcome.action == "allow"
    assert outcome.decisions == []


async def test_rule_disables_a_detector() -> None:
    stub = _Stub("pii", DetectorVerdict(action="block"))
    runner = GuardrailRunner(_dets(stub), [GuardrailRule(detector="pii", enabled=False)])
    outcome = await runner.check("hello", tier="inline", ctx=_ctx())
    assert stub.calls == []
    assert outcome.action == "allow"


async def test_allow_with_detail_is_recorded_as_an_event() -> None:
    stub = _Stub("injection", DetectorVerdict(action="allow", detail="weak signal", confidence=0.4))
    outcome = await GuardrailRunner(_dets(stub)).check("hm", tier="inline", ctx=_ctx())
    assert outcome.action == "allow"
    assert [d.action for d in outcome.decisions] == ["allow"]
    assert outcome.decisions[0].detail == "weak signal"


async def test_redactions_chain_across_detectors() -> None:
    first = _Stub("a", DetectorVerdict(action="redact", redacted_text="x [A] z"), priority=10)
    second = _Stub("b", DetectorVerdict(action="redact", redacted_text="x [A] [B]"), priority=20)
    outcome = await GuardrailRunner(_dets(first, second)).check("x y z", tier="inline", ctx=_ctx())
    assert first.calls == ["x y z"]
    assert second.calls == ["x [A] z"]  # saw the already-redacted text
    assert outcome.text == "x [A] [B]"
    assert outcome.action == "redact"


async def test_terminal_action_stops_the_chain() -> None:
    blocker = _Stub("inj", DetectorVerdict(action="block", detail="bad"), priority=10)
    later = _Stub("pii", _ALLOW, priority=20)
    outcome = await GuardrailRunner(_dets(blocker, later)).check("text", tier="inline", ctx=_ctx())
    assert outcome.action == "block"
    assert outcome.blocking_decision is not None
    assert outcome.blocking_decision.detector == "inj"
    assert later.calls == []


async def test_rule_action_override_maps_a_failing_verdict() -> None:
    stub = _Stub("groundedness", DetectorVerdict(action="block", detail="ungrounded"))
    runner = GuardrailRunner(_dets(stub), [GuardrailRule(detector="groundedness", action="flag")])
    outcome = await runner.check("claim", tier="inline", ctx=_ctx("out"))
    # `flag` is not terminal: the decision records, nothing blocks.
    assert outcome.action == "allow"
    assert [d.action for d in outcome.decisions] == ["flag"]


async def test_direction_and_tier_filtering() -> None:
    in_only = _Stub("size", DetectorVerdict(action="block"), passes=frozenset({"in"}))
    async_only = _Stub("judge", DetectorVerdict(action="block"), tier="async")
    runner = GuardrailRunner(_dets(in_only, async_only))
    outcome = await runner.check("text", tier="inline", ctx=_ctx("out"))
    assert outcome.action == "allow"
    assert in_only.calls == [] and async_only.calls == []


async def test_tier_override_opts_a_judge_into_inline() -> None:
    judge = _Stub("moderation", DetectorVerdict(action="block"), tier="async")
    runner = GuardrailRunner(
        _dets(judge), [GuardrailRule(detector="moderation", tier_override="inline")]
    )
    outcome = await runner.check("text", tier="inline", ctx=_ctx("out"))
    assert outcome.action == "block"


async def test_rule_config_merges_over_call_config() -> None:
    stub = _Stub("schema", _ALLOW)
    runner = GuardrailRunner(
        _dets(stub), [GuardrailRule(detector="schema", config={"max_bytes": 9})]
    )
    await runner.check("t", tier="inline", ctx=_ctx(config={"chunks": ["c"], "max_bytes": 1}))
    assert stub.seen_config == {"chunks": ["c"], "max_bytes": 9}


class _Boom:
    name = "boom"
    passes: ClassVar[frozenset[Literal["in", "out"]]] = frozenset({"in", "out"})

    async def check(self, text: str, ctx: GuardrailContext) -> DetectorVerdict:
        raise RuntimeError("kaput")


async def test_detector_error_fails_open_with_a_warning_decision() -> None:
    later = _Stub("z_later", _ALLOW)
    outcome = await GuardrailRunner(_dets(_Boom(), later)).check("text", tier="inline", ctx=_ctx())
    assert outcome.action == "allow"
    warning = outcome.decisions[0]
    assert warning.error is True and warning.action == "allow"
    assert "kaput" in (warning.detail or "")
    assert later.calls == ["text"]  # fail-open continues the chain


async def test_detector_error_fails_closed_when_configured() -> None:
    runner = GuardrailRunner(_dets(_Boom()), [GuardrailRule(detector="boom", fail_closed=True)])
    outcome = await runner.check("text", tier="inline", ctx=_ctx())
    assert outcome.action == "block"
    assert outcome.blocking_decision is not None and outcome.blocking_decision.error is True


class _Hang:
    name = "hang"
    passes: ClassVar[frozenset[Literal["in", "out"]]] = frozenset({"in"})

    async def check(self, text: str, ctx: GuardrailContext) -> DetectorVerdict:
        await asyncio.sleep(60)
        return _ALLOW


async def test_hung_detector_times_out_into_the_error_policy() -> None:
    runner = GuardrailRunner(_dets(_Hang()), timeout_s=0.01)
    outcome = await runner.check("text", tier="inline", ctx=_ctx())
    assert outcome.action == "allow"
    assert outcome.decisions[0].error is True
