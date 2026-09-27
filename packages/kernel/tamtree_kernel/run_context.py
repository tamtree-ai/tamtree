"""The engine's execution context: the plugin `ExecutionContext` plus run events.

`emit_event` streams a `RunEvent` (a token, an act/observe pair) to the run's
live feed. The event vocabulary is the kernel's wire format, and no plugin, no
example and no `tamtree_nodes` node has ever constructed one, so the method is
not plugin contract (D17, C1). First-party nodes that stream — the agent and
chat nodes in `tamtree_ai` — type their emitting helpers against `RunContext`
and narrow once, at `execute`, with `as_run_context`.
"""

from typing import Protocol, cast, runtime_checkable

from tamtree_plugin_sdk.context import ExecutionContext

from tamtree_kernel.events import RunEvent


@runtime_checkable
class RunContext(ExecutionContext, Protocol):
    async def emit_event(self, event: RunEvent) -> None: ...


def as_run_context(ctx: ExecutionContext) -> RunContext:
    """Narrow a node's context to the engine's, or fail loudly.

    A `Node.execute` keeps the plugin signature, so the narrowing happens here.
    Only `emit_event` is checked: it is the one member `RunContext` adds, and a
    full `isinstance` against a runtime-checkable Protocol would probe every
    member of `ExecutionContext` on every call."""
    if not callable(getattr(ctx, "emit_event", None)):
        raise TypeError(
            f"{type(ctx).__name__} has no emit_event: this node streams run events "
            "and runs only in the engine (or under tamtree_kernel.testing.FakeRunContext)"
        )
    return cast(RunContext, ctx)
