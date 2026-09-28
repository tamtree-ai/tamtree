"""§17.13 step suspension: the SDK half (cloud-functions F2.1).

What a node sees — `prepare_resume`, `suspend`, `state` — and the test doubles
a plugin author drives it through. The engine half (the token table, the
workflow wait) is tested where it lives.
"""

from datetime import UTC, datetime
from typing import Any, ClassVar

import pytest
from pydantic import ValidationError
from tamtree_plugin_sdk import (
    STATE_MAX_BYTES,
    CallbackWait,
    ExecutionContext,
    Item,
    NodeManifest,
    PollingNode,
    PollOutcome,
    PollWait,
    ResumableNode,
    ResumeEvent,
    StepSuspended,
    SuspensionStateTooLarge,
    can_poll,
    can_resume,
)
from tamtree_plugin_sdk.testing import FakeExecutionContext, NodeTestKit

_MANIFEST = NodeManifest(
    name="test.waits",
    display_name="Waits",
    description="Suspends for a callback",
    category="test",
    kind="action",
    inputs=[],
    outputs=[],
    params=[],
)


class _CallbackNode:
    manifest: ClassVar[NodeManifest] = _MANIFEST

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        handle = await ctx.prepare_resume(max_wait_s=60)
        ctx.suspend(CallbackWait(handle=handle), state={"job": "j-1"})

    async def resume(self, ctx: ExecutionContext, event: ResumeEvent) -> dict[str, list[Item]]:
        return {"main": [Item(json={"job": ctx.state()["job"], "body": event.body.decode()})]}


class _PollNode:
    manifest: ClassVar[NodeManifest] = _MANIFEST

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        ctx.suspend(PollWait(max_wait_s=600), state={"status_url": "https://x.test/s/1"})

    async def poll(self, ctx: ExecutionContext) -> PollOutcome:
        return PollOutcome(done=True, output={"main": [Item(json=ctx.state())]})


class _NoResumeNode:
    manifest: ClassVar[NodeManifest] = _MANIFEST

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        handle = await ctx.prepare_resume(max_wait_s=60)
        ctx.suspend(CallbackWait(handle=handle), state={})


def _event(body: bytes = b"done") -> ResumeEvent:
    return ResumeEvent(body=body, received_at=datetime.now(UTC))


def test_the_fake_context_is_still_an_execution_context() -> None:
    # The Protocol grew three members; a double that lacks one stops being
    # `isinstance`-true and every node test built on it would notice at boot.
    assert isinstance(FakeExecutionContext(), ExecutionContext)


def test_suspend_raises_past_a_nodes_own_except_exception() -> None:
    ctx = FakeExecutionContext()
    with pytest.raises(StepSuspended) as caught:
        try:
            ctx.suspend(PollWait(max_wait_s=10), state={"a": 1})
        except Exception:  # what a node's own error handling looks like
            pytest.fail("StepSuspended must not be an Exception")
    assert caught.value.how.kind == "poll"
    assert caught.value.state == {"a": 1}


def test_state_over_the_cap_is_refused() -> None:
    ctx = FakeExecutionContext()
    with pytest.raises(SuspensionStateTooLarge, match="limit"):
        ctx.suspend(PollWait(max_wait_s=10), state={"blob": "x" * STATE_MAX_BYTES})


def test_state_that_is_not_json_is_refused() -> None:
    ctx = FakeExecutionContext()
    with pytest.raises(SuspensionStateTooLarge, match="not JSON"):
        ctx.suspend(PollWait(max_wait_s=10), state={"when": datetime.now(UTC)})


def test_poll_outcome_carries_output_only_when_done() -> None:
    with pytest.raises(ValidationError):
        PollOutcome(done=True)
    with pytest.raises(ValidationError):
        PollOutcome(done=False, output={"main": []})
    assert PollOutcome(done=False, retry_after_s=30).retry_after_s == 30


def test_capability_checks_read_the_optional_methods() -> None:
    assert can_resume(_CallbackNode) and not can_poll(_CallbackNode)
    assert can_poll(_PollNode()) and not can_resume(_PollNode())
    assert isinstance(_CallbackNode(), ResumableNode)
    assert isinstance(_PollNode(), PollingNode)


async def test_the_kit_drives_a_callback_node_end_to_end() -> None:
    kit = NodeTestKit(_CallbackNode())
    suspended = await kit.run_until_suspended()
    assert isinstance(suspended.how, CallbackWait)
    [handle] = kit.resume_handles
    assert suspended.how.handle == handle
    assert handle.url.startswith("https://")

    out = await kit.state(suspended.state).resume(_event(b"hello"))
    assert out["main"][0].json_ == {"job": "j-1", "body": "hello"}


async def test_the_kit_drives_a_poll_node() -> None:
    kit = NodeTestKit(_PollNode())
    suspended = await kit.run_until_suspended()
    outcome = await kit.state(suspended.state).poll()
    assert outcome.done
    assert outcome.output is not None
    assert outcome.output["main"][0].json_ == {"status_url": "https://x.test/s/1"}


async def test_the_kit_refuses_a_callback_suspend_without_resume() -> None:
    with pytest.raises(AssertionError, match="no resume"):
        await NodeTestKit(_NoResumeNode()).run_until_suspended()


async def test_the_kit_says_so_when_a_node_finishes_instead() -> None:
    class _Finishes:
        manifest: ClassVar[NodeManifest] = _MANIFEST

        async def execute(self, ctx: Any) -> dict[str, list[Item]]:
            return {"main": []}

    with pytest.raises(AssertionError, match="expected the node to suspend"):
        await NodeTestKit(_Finishes()).run_until_suspended()
