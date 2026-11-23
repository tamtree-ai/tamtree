"""App node — the pin, the dispatch, and what comes back (D16 batch 6, D-RT8).

The node is deliberately thin: everything below the dispatch is the Code node's
runtime, so what is worth testing here is the part that is *not* shared — that
the step names an App version rather than carrying code, that a half-filled pin
is the author's error and says so, and that a driver with nowhere to run an App
refuses by name instead of returning something empty.
"""

import re
from typing import Any

import pytest
from tamtree_kernel.workspace_runtime import (
    CLIENT_NOT_INSTALLED,
    NO_APP_RUNTIME_CONFIGURED,
    NO_WORKSPACE_RUNTIME,
)
from tamtree_nodes import AppNode, SubprocessToolRuntime
from tamtree_nodes.testing import NodeTestContext
from tamtree_plugin_sdk import (
    Item,
    NodeConfigurationError,
    StepExecutionError,
    ToolLimits,
    ToolResult,
    ToolSpec,
)


class RecordingRuntime:
    """A driver that records the dispatch and answers with a fixed result."""

    def __init__(self, result: ToolResult | None = None) -> None:
        self.calls: list[tuple[ToolSpec, dict[str, Any], ToolLimits]] = []
        self._result = result or ToolResult(
            ok=True, output={"items": [{"json": {"total": 42}}]}, error=None, duration_ms=1
        )

    async def execute(
        self,
        tool: ToolSpec,
        input: dict[str, Any],
        *,
        workspace_id: str,
        idempotency_key: str | None,
        limits: ToolLimits,
        binary_store: Any | None = None,
    ) -> ToolResult:
        self.calls.append((tool, input, limits))
        return self._result


def _ctx(**params: Any) -> NodeTestContext:
    pin: dict[str, Any] = {
        "app_id": "9d3a0d1e-0000-4000-8000-000000000001",
        "app_version": "3",
        "entrypoint": "price_order",
    }
    return NodeTestContext(
        inputs={"main": [Item.model_validate({"json": {"sku": "a"}})]},
        params={**pin, **params},
    )


async def test_the_step_names_an_app_version_rather_than_carrying_code() -> None:
    """The whole difference between the two nodes, at the wire: `kind="app"`
    and a pin the driver resolves, with no `code` anywhere in it."""
    runtime = RecordingRuntime()
    await AppNode(runtime).execute(_ctx())

    tool, sent, _ = runtime.calls[0]
    assert tool.kind == "app"
    assert (sent["app_id"], sent["app_version"], sent["entrypoint"]) == (
        "9d3a0d1e-0000-4000-8000-000000000001",
        "3",
        "price_order",
    )
    assert "code" not in sent
    # The payload half: what the App is run *against*, in the Code node's shape,
    # because an App and a snippet read their input the same way.
    assert sent["items"] == [{"json": {"sku": "a"}, "binary": None}]
    assert sent["workspace_id"] == "ws_test"


async def test_the_limits_come_from_the_step() -> None:
    runtime = RecordingRuntime()
    await AppNode(runtime).execute(
        _ctx(timeout_s=120, network="allowlist", network_hosts=[{"value": "api.example.com"}])
    )
    _, _, limits = runtime.calls[0]
    assert limits.timeout_s == 120
    assert limits.network == "allowlist"
    assert limits.egress_allowlist == ["api.example.com"]


@pytest.mark.parametrize("missing", ["app_id", "app_version", "entrypoint"])
async def test_a_half_filled_pin_is_the_authors_error(missing: str) -> None:
    """`NodeConfigurationError`, not a bare failure: a blank field is the flow,
    not the platform, and the run banner must not apologise for an outage over
    it."""
    runtime = RecordingRuntime()
    with pytest.raises(NodeConfigurationError):
        await AppNode(runtime).execute(_ctx(**{missing: ""}))
    assert runtime.calls == []


async def test_returned_items_become_the_steps_output() -> None:
    node = AppNode(RecordingRuntime())
    out = await node.execute(_ctx())
    assert [item.json_ for item in out["main"]] == [{"total": 42}]


async def test_a_bare_object_is_wrapped_the_way_a_code_step_is() -> None:
    runtime = RecordingRuntime(
        ToolResult(ok=True, output={"items": [{"total": 7}]}, error=None, duration_ms=1)
    )
    out = await AppNode(runtime).execute(_ctx())
    assert [item.json_ for item in out["main"]] == [{"total": 7}]


async def test_something_other_than_a_list_of_objects_fails_the_step() -> None:
    runtime = RecordingRuntime(
        ToolResult(ok=True, output={"items": "nope"}, error=None, duration_ms=1)
    )
    with pytest.raises(RuntimeError, match="list of objects"):
        await AppNode(runtime).execute(_ctx())


async def test_a_failed_run_carries_the_drivers_words() -> None:
    runtime = RecordingRuntime(
        ToolResult(ok=False, output=None, error="the runtime is asleep", duration_ms=1)
    )
    with pytest.raises(RuntimeError, match="the runtime is asleep"):
        await AppNode(runtime).execute(_ctx())


async def test_an_apps_prints_reach_the_step() -> None:
    # D16 (F): `https://docs.tamtree.io/developer-guide/add-capabilities/apps/`
    # used to carry a warning box saying an
    # App author could not read their own `print()` back. This is the assertion that
    # replaced it.
    runtime = RecordingRuntime(
        ToolResult(
            ok=True,
            output={"items": [], "logs": ["priced 3 lines", "done"]},
            error=None,
            duration_ms=1,
        )
    )
    ctx = _ctx()
    await AppNode(runtime).execute(ctx)
    assert ctx.logs == ["priced 3 lines", "done"]


async def test_a_failed_app_still_reports_what_it_printed() -> None:
    # The agent puts the capture on `output_json` even when `ok` is false, and
    # the node reports before it checks `ok` — so the two halves have to agree
    # for this to pass.
    runtime = RecordingRuntime(
        ToolResult(ok=False, output={"logs": ["got here"]}, error="boom", duration_ms=1)
    )
    ctx = _ctx()
    with pytest.raises(RuntimeError, match="boom"):
        await AppNode(runtime).execute(ctx)
    assert ctx.logs == ["got here"]


async def test_a_refusal_with_no_output_reports_no_logs_at_all() -> None:
    # A deployment with no App Runtime never reached a sandbox. `None` on the
    # step row says "never captured", which is the truth, rather than an empty
    # list claiming the App ran and printed nothing.
    runtime = RecordingRuntime(
        ToolResult(ok=False, output=None, error="the runtime is asleep", duration_ms=1)
    )
    ctx = _ctx()
    with pytest.raises(RuntimeError):
        await AppNode(runtime).execute(ctx)
    assert ctx.logs is None


async def test_without_a_runtime_bound_the_subprocess_driver_refuses_by_name() -> None:
    """A deployment with no App Runtime cannot run an App in a weaker sandbox —
    there is nothing to weaken *to*, because the image Pipeline B built is the
    App. So the refusal is right; what it must not do is name the class that
    happens to be refusing. The reader's problem is an unconfigured deployment,
    and `NodeConfigurationError` is what carries that sentence to them verbatim
    instead of a `platform.unexpected` ref and a spent retry budget."""
    with pytest.raises(NodeConfigurationError, match="no App Runtime configured"):
        await AppNode(SubprocessToolRuntime()).execute(_ctx())


@pytest.mark.parametrize(
    "refusal",
    [CLIENT_NOT_INSTALLED, NO_WORKSPACE_RUNTIME, NO_APP_RUNTIME_CONFIGURED],
)
async def test_a_configuration_refusal_is_never_a_retryable_step_failure(refusal: str) -> None:
    """All three refusals reach the node the same way a real failure does — as a
    `ToolResult` with `ok=False` — and all three are the operator's, not the
    author's, and not attempt one of three."""
    runtime = RecordingRuntime(ToolResult(ok=False, output=None, error=refusal, duration_ms=1))
    with pytest.raises(NodeConfigurationError, match=re.escape(refusal)):
        await AppNode(runtime).execute(_ctx())


async def test_an_app_that_raised_is_the_author_s_to_read_not_a_platform_ref() -> None:
    """The other side of the refusal test above, and the reason both exist.

    A published App raising `ValueError` is the tenant's code failing, not this
    deployment failing — so the node raises `StepExecutionError`, which the
    engine banners as `workflow.step_failed` carrying this sentence. A bare
    `RuntimeError` here bannered as `platform.unexpected`: *"not caused by your
    workflow configuration"*, over a line the author wrote.
    """
    runtime = RecordingRuntime(
        ToolResult(
            ok=False,
            output={"logs": ["about to fail"]},
            error="ValueError: this App failed on purpose",
            duration_ms=1,
        )
    )
    with pytest.raises(StepExecutionError, match="this App failed on purpose") as raised:
        await AppNode(runtime).execute(_ctx())
    # Still a `RuntimeError` underneath, so every `except RuntimeError` around
    # a node call — and every test written against one — is unaffected.
    assert isinstance(raised.value, RuntimeError)
    assert not isinstance(raised.value, NodeConfigurationError)
