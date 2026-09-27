"""Kernel fakes: the plugin fakes plus what only the engine's context has."""

from typing import Any

from tamtree_plugin_sdk.testing.fakes import FakeExecutionContext

from tamtree_kernel.events import RunEvent


class FakeRunContext(FakeExecutionContext):
    """`FakeExecutionContext` that also satisfies `RunContext` (D17, C1): the
    events a streaming first-party node emits collect on `.events`, in order."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.events: list[RunEvent] = []

    async def emit_event(self, event: RunEvent) -> None:
        self.events.append(event)
