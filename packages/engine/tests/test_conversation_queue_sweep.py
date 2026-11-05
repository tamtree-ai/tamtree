"""Chat midturn message B4: the conversation-queue recovery sweep's decisions
(design §5). What a tick does with each conversation that has a message
waiting turns on one Temporal answer — is the turn in front of it still
running? — so the runs client is a double here; the Postgres half is
`packages/server/tests/test_conversation_queue.py`."""

from types import SimpleNamespace
from typing import Any

from tamtree_engine import (
    ConversationQueueSweepInput,
    EngineSettings,
    RuntimeContext,
    StrandedConversation,
)
from tamtree_engine.activities import ConversationQueueActivities
from tamtree_engine.models import ExpiredMessage
from tamtree_kernel import PluginRegistry
from temporalio.client import Client, WorkflowExecutionStatus
from temporalio.service import RPCError, RPCStatusCode
from temporalio.testing import ActivityEnvironment


class FakeSweeper:
    def __init__(self, stranded: list[StrandedConversation], *, expired: int = 0) -> None:
        self._stranded = stranded
        self._expired = expired
        self.recovered: list[str] = []

    async def expire_waiting(self, *, older_than_s: int, limit: int) -> list[ExpiredMessage]:
        return [
            ExpiredMessage(workspace_id="ws-1", run_id=f"run-{n}", message_id=f"msg-{n}")
            for n in range(self._expired)
        ]

    async def stranded(self, *, older_than_s: int, limit: int) -> list[StrandedConversation]:
        return self._stranded

    async def recover(self, conversation: StrandedConversation, *, temporal: Any) -> str | None:
        self.recovered.append(conversation.conversation_id)
        return f"run-{conversation.conversation_id}"


class FakeRunsClient:
    """`describe` answers from `workflows`: a status, or absent (NOT_FOUND)."""

    def __init__(self, workflows: dict[str, WorkflowExecutionStatus]) -> None:
        self._workflows = workflows

    def get_workflow_handle(self, workflow_id: str) -> Any:
        async def describe() -> Any:
            if workflow_id not in self._workflows:
                raise RPCError("not found", RPCStatusCode.NOT_FOUND, b"")
            return SimpleNamespace(status=self._workflows[workflow_id])

        return SimpleNamespace(describe=describe)


async def _sweep(sweeper: FakeSweeper, client: FakeRunsClient) -> Any:
    async def runs_client() -> Client:
        return client  # type: ignore[return-value]

    ctx = RuntimeContext(
        registry=PluginRegistry(),
        settings=EngineSettings(),
        conversation_queue=sweeper,
    )
    activities = ConversationQueueActivities(ctx, runs_client=runs_client)
    return await ActivityEnvironment().run(
        activities.sweep_conversation_queues, ConversationQueueSweepInput()
    )


def _stranded(cid: str, pointer: str | None) -> StrandedConversation:
    return StrandedConversation(workspace_id="ws-1", conversation_id=cid, pointer=pointer)


async def test_a_message_behind_a_running_turn_is_left_to_that_turn() -> None:
    sweeper = FakeSweeper([_stranded("busy", "conv-busy-r1")])
    client = FakeRunsClient({"conv-busy-r1": WorkflowExecutionStatus.RUNNING})

    result = await _sweep(sweeper, client)

    assert (result.recovered, result.still_running) == (0, 1)
    assert sweeper.recovered == []


async def test_a_message_behind_a_finished_or_missing_turn_is_started() -> None:
    """The advance was missed: the turn ended (terminated, or the worker died
    before the commit), or its pointer was already cleared."""
    sweeper = FakeSweeper(
        [
            _stranded("ended", "conv-ended-r1"),
            _stranded("gone", "conv-gone-r1"),
            _stranded("cleared", None),
        ],
        expired=2,
    )
    client = FakeRunsClient({"conv-ended-r1": WorkflowExecutionStatus.TERMINATED})

    result = await _sweep(sweeper, client)

    assert (result.expired, result.recovered, result.still_running) == (2, 3, 0)
    assert sweeper.recovered == ["ended", "gone", "cleared"]


async def test_a_worker_without_the_seam_reports_an_empty_tick() -> None:
    async def runs_client() -> Client:
        raise AssertionError("no seam, so no Temporal call")

    ctx = RuntimeContext(registry=PluginRegistry(), settings=EngineSettings())
    activities = ConversationQueueActivities(ctx, runs_client=runs_client)
    result = await ActivityEnvironment().run(
        activities.sweep_conversation_queues, ConversationQueueSweepInput()
    )
    assert (result.expired, result.recovered) == (0, 0)
