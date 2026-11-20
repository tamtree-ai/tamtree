"""OB2-T12: the workspace-routing fan-out exporter.

The accept-critical property is **isolation**: one workspace's collector being
down, slow or hostile must not touch another workspace's export, and must never
reach the run that produced the span. That is what most of this file pins,
alongside the two things that decide *what* a destination is allowed to see —
the workspace it belongs to, and whether it asked for content.

No network and no real collector: `build_connector_exporter` is the seam, and
these fakes stand in for one.
"""

import time
from typing import Any, cast

import pytest
from opentelemetry.sdk.trace.export import SpanExportResult
from opentelemetry.trace import SpanContext, Status, StatusCode, TraceFlags
from tamtree_server import telemetry_connectors
from tamtree_server.telemetry import CONTENT_ATTRIBUTES, FilteredSpan, OperatorContentFilter
from tamtree_server.telemetry_connectors import (
    ConnectorConfig,
    WorkspaceConnectorRouter,
    WorkspaceRoutingSpanProcessor,
)

WS_A = "11111111-1111-4111-8111-111111111111"
WS_B = "22222222-2222-4222-8222-222222222222"


class FakeSpan:
    """The slice of `ReadableSpan` the pipeline touches."""

    def __init__(self, workspace_id: str, **attributes: Any) -> None:
        self.attributes: dict[str, Any] = {"tamtree.workspace_id": workspace_id, **attributes}
        self.name = "run"
        self.status = Status(StatusCode.OK)
        self.context = SpanContext(
            trace_id=1,
            span_id=2,
            is_remote=False,
            trace_flags=TraceFlags(TraceFlags.SAMPLED),
        )


class FakeExporter:
    """Records what it was handed, and can be told to misbehave."""

    def __init__(self, *, raises: bool = False, hangs: float = 0.0) -> None:
        self.batches: list[list[Any]] = []
        self.raises = raises
        self.hangs = hangs
        self.shutdown_called = False

    def export(self, spans: Any) -> Any:
        batch = list(spans)
        if self.hangs:
            time.sleep(self.hangs)
        if self.raises:
            raise RuntimeError("collector is on fire")
        self.batches.append(batch)
        return SpanExportResult.SUCCESS

    def shutdown(self) -> None:
        self.shutdown_called = True

    def force_flush(self, timeout_millis: int = 30_000) -> bool:
        return True

    @property
    def spans(self) -> list[Any]:
        return [span for batch in self.batches for span in batch]


class Collectors:
    """The fake collectors behind `build_connector_exporter`.

    `misbehave` pre-registers an exporter for a connector id, so a test can say
    "this one raises" before the runtime that will use it exists; `built` is
    what was actually handed out."""

    def __init__(self) -> None:
        self.built: dict[str, FakeExporter] = {}
        self._planned: dict[str, FakeExporter] = {}

    def misbehave(self, connector_id: str, exporter: FakeExporter) -> None:
        self._planned[connector_id] = exporter

    def build(self, config: ConnectorConfig) -> FakeExporter:
        exporter = self._planned.get(config.id) or FakeExporter()
        self.built[config.id] = exporter
        return exporter

    def __getitem__(self, connector_id: str) -> FakeExporter:
        return self.built[connector_id]


@pytest.fixture
def exporters(monkeypatch: pytest.MonkeyPatch) -> Collectors:
    collectors = Collectors()
    monkeypatch.setattr(telemetry_connectors, "build_connector_exporter", collectors.build)
    return collectors


def _config(connector_id: str, workspace_id: str, **kwargs: Any) -> ConnectorConfig:
    return ConnectorConfig(
        id=connector_id,
        workspace_id=workspace_id,
        name=connector_id,
        preset="generic-otlp",
        endpoint="https://collector.example:4318/v1/traces",
        headers={"X-Api-Key": "secret"},
        fingerprint=f"{connector_id}:1",
        **kwargs,
    )


def _router(*configs: ConnectorConfig) -> WorkspaceConnectorRouter:
    target = WorkspaceConnectorRouter()
    target.enable(refresh=lambda workspace_id: None)
    by_workspace: dict[str, list[ConnectorConfig]] = {}
    for config in configs:
        by_workspace.setdefault(config.workspace_id, []).append(config)
    for workspace_id, group in by_workspace.items():
        target.apply(workspace_id, group)
    return target


def _flush(target: WorkspaceConnectorRouter, *workspaces: str) -> None:
    for workspace_id in workspaces:
        target.force_flush(workspace_id)


# --- routing ------------------------------------------------------------------


def test_spans_reach_only_their_own_workspace(exporters: Collectors) -> None:
    """The whole feature in one assertion: two tenants, two destinations, and
    neither sees the other's traces."""
    target = _router(_config("a", WS_A), _config("b", WS_B))

    target.route(FakeSpan(WS_A, **{"tamtree.run_id": "run-a"}))
    target.route(FakeSpan(WS_B, **{"tamtree.run_id": "run-b"}))
    _flush(target, WS_A, WS_B)

    assert [s.attributes["tamtree.run_id"] for s in exporters["a"].spans] == ["run-a"]
    assert [s.attributes["tamtree.run_id"] for s in exporters["b"].spans] == ["run-b"]


def test_a_span_with_no_workspace_goes_nowhere(exporters: Collectors) -> None:
    target = _router(_config("a", WS_A))
    span = FakeSpan(WS_A)
    span.attributes.pop("tamtree.workspace_id")

    target.route(span)
    _flush(target, WS_A)

    assert exporters["a"].spans == []


def test_two_connectors_on_one_workspace_both_receive(
    exporters: Collectors,
) -> None:
    target = _router(_config("a", WS_A), _config("a2", WS_A))
    target.route(FakeSpan(WS_A))
    _flush(target, WS_A)

    assert len(exporters["a"].spans) == 1
    assert len(exporters["a2"].spans) == 1


# --- isolation (the accept-critical property) ---------------------------------


def test_a_raising_exporter_does_not_stop_the_other(
    exporters: Collectors,
) -> None:
    exporters.misbehave("broken", FakeExporter(raises=True))
    target = _router(_config("broken", WS_A), _config("healthy", WS_A))

    target.route(FakeSpan(WS_A))
    _flush(target, WS_A)

    assert len(exporters["healthy"].spans) == 1
    broken = next(row for row in target.status(WS_A) if row["id"] == "broken")
    assert broken["last_ok"] is False
    assert broken["last_error"]


def test_a_failing_exporter_never_reaches_the_caller(
    exporters: Collectors,
) -> None:
    """A span is emitted by a run. If exporting could raise, a collector outage
    would fail the customer's workflow — so routing swallows everything."""
    exporters.misbehave("broken", FakeExporter(raises=True))
    target = _router(_config("broken", WS_A))
    processor = WorkspaceRoutingSpanProcessor(target)

    processor.on_end(FakeSpan(WS_A))  # must not raise
    _flush(target, WS_A)

    assert target.status(WS_A)[0]["last_ok"] is False


def test_a_slow_exporter_does_not_hold_up_a_healthy_one(
    exporters: Collectors,
) -> None:
    """Each connector owns its queue and its thread, so a hanging collector
    delays only its own backlog."""
    exporters.misbehave("slow", FakeExporter(hangs=1.5))
    target = _router(_config("slow", WS_A), _config("fast", WS_A))

    target.route(FakeSpan(WS_A))
    started = time.monotonic()
    target.force_flush(WS_A, connector_id="fast")
    elapsed = time.monotonic() - started

    assert len(exporters["fast"].spans) == 1
    assert elapsed < 1.0, "the fast connector waited on the slow one"


# --- content gating (OB2-D7) --------------------------------------------------


def _content_span(workspace_id: str) -> FakeSpan:
    span = FakeSpan(
        workspace_id,
        **{
            "gen_ai.prompt": "[{'role': 'user', 'content': 'my salary is'}]",
            "gen_ai.completion": "a completion",
            "tamtree.tool.result_summary": "a customer record",
            "gen_ai.usage.input_tokens": 12,
        },
    )
    span.status = Status(StatusCode.ERROR, "ValueError: the user's email is bad@example.com")
    return span


def test_content_is_stripped_for_a_connector_that_did_not_ask(
    exporters: Collectors,
) -> None:
    target = _router(_config("quiet", WS_A, export_content=False))

    target.route(_content_span(WS_A))
    _flush(target, WS_A)

    exported = exporters["quiet"].spans[0]
    assert not (CONTENT_ATTRIBUTES & set(exported.attributes))
    # Metadata still rides — stripping content is not stripping the trace.
    assert exported.attributes["gen_ai.usage.input_tokens"] == 12
    # And the error *status* survives while its description does not: an
    # operator still sees that the span failed (OB2-D2).
    assert exported.status.status_code is StatusCode.ERROR
    assert not exported.status.description


def test_content_rides_to_a_connector_that_asked(exporters: Collectors) -> None:
    target = _router(_config("loud", WS_A, export_content=True))

    target.route(_content_span(WS_A))
    _flush(target, WS_A)

    exported = exporters["loud"].spans[0]
    assert "my salary is" in exported.attributes["gen_ai.prompt"]
    assert exported.status.description


def test_one_connector_asking_does_not_widen_another(
    exporters: Collectors,
) -> None:
    """The filter is per consumer, so the span object itself keeps its content
    while each destination gets its own view."""
    target = _router(
        _config("loud", WS_A, export_content=True),
        _config("quiet", WS_A, export_content=False),
    )

    target.route(_content_span(WS_A))
    _flush(target, WS_A)

    assert "gen_ai.prompt" in exporters["loud"].spans[0].attributes
    assert "gen_ai.prompt" not in exporters["quiet"].spans[0].attributes


def test_wants_content_reports_what_the_emitters_should_attach() -> None:
    target = _router(_config("quiet", WS_A, export_content=False))
    assert target.wants_content(WS_A) is False

    target.apply(WS_A, [_config("loud", WS_A, export_content=True)])
    assert target.wants_content(WS_A) is True
    # A workspace this process has never loaded says no rather than guessing.
    assert target.wants_content(WS_B) is False


def test_the_operator_filter_keeps_w1_behaviour(monkeypatch: pytest.MonkeyPatch) -> None:
    """The operator's collector sees content only under TAMTREE_OTEL_CONTENT —
    the same wire behaviour as before content moved onto the span."""
    inner = FakeExporter()
    filtered = OperatorContentFilter(inner)

    monkeypatch.delenv("TAMTREE_OTEL_CONTENT", raising=False)
    filtered.export([_content_span(WS_A)])
    assert "gen_ai.prompt" not in inner.spans[0].attributes

    monkeypatch.setenv("TAMTREE_OTEL_CONTENT", "1")
    filtered.export([_content_span(WS_A)])
    assert "gen_ai.prompt" in inner.spans[1].attributes


# --- D7: nothing configured, nothing exported ---------------------------------


def test_a_disabled_router_exports_nothing(exporters: Collectors) -> None:
    """The flag-off case. A router that was never enabled routes nowhere, which
    is what an install without TAMTREE_WORKSPACE_EXPORT runs."""
    target = WorkspaceConnectorRouter()  # never enabled
    target.route(FakeSpan(WS_A))
    assert target.status(WS_A) == []
    assert exporters.built == {}  # nothing was even built


def test_a_workspace_with_no_connectors_exports_nothing(
    exporters: Collectors,
) -> None:
    target = _router(_config("a", WS_A))
    target.apply(WS_B, [])

    target.route(FakeSpan(WS_B))
    _flush(target, WS_B)

    assert exporters["a"].spans == []


# --- config lifecycle ---------------------------------------------------------


def test_an_unchanged_connector_is_not_rebuilt(exporters: Collectors) -> None:
    """A refresh tick that finds nothing new keeps the queue it already has —
    rebuilding would drop whatever was in flight and re-decrypt for nothing."""
    target = _router(_config("a", WS_A))
    first = target.status(WS_A)[0]
    target.route(FakeSpan(WS_A))

    target.apply(WS_A, [_config("a", WS_A)])  # same fingerprint

    _flush(target, WS_A)
    assert len(exporters["a"].spans) == 1, "the queued span survived the refresh"
    assert target.status(WS_A)[0]["id"] == first["id"]


def test_a_changed_connector_is_rebuilt_and_the_old_one_shut_down(
    exporters: Collectors,
) -> None:
    target = _router(_config("a", WS_A))
    original = exporters["a"]

    changed = ConnectorConfig(
        id="a",
        workspace_id=WS_A,
        name="a",
        preset="generic-otlp",
        endpoint="https://elsewhere.example:4318/v1/traces",
        headers={"X-Api-Key": "rotated"},
        fingerprint="a:2",
    )
    target.apply(WS_A, [changed])

    assert original.shutdown_called
    target.route(FakeSpan(WS_A))
    _flush(target, WS_A)
    assert len(exporters["a"].spans) == 1  # the replacement, freshly built


def test_a_removed_connector_stops_receiving(exporters: Collectors) -> None:
    target = _router(_config("a", WS_A))
    target.apply(WS_A, [])

    target.route(FakeSpan(WS_A))
    _flush(target, WS_A)

    assert exporters["a"].spans == []
    assert exporters["a"].shutdown_called
    assert target.status(WS_A) == []


def test_spans_seen_before_config_loads_are_held_then_delivered(
    exporters: Collectors,
) -> None:
    """A process's first span for a workspace arrives before any config load.
    Holding it briefly is the difference between a trace that starts at the
    beginning and one that starts a minute in."""
    asked: list[str] = []
    target = WorkspaceConnectorRouter()
    target.enable(refresh=asked.append)

    target.route(FakeSpan(WS_A, **{"tamtree.run_id": "early"}))
    assert asked == [WS_A], "the first span asks for a load immediately"

    target.apply(WS_A, [_config("a", WS_A)])
    _flush(target, WS_A)

    assert [s.attributes["tamtree.run_id"] for s in exporters["a"].spans] == ["early"]


def test_held_spans_are_bounded(exporters: Collectors) -> None:
    """The buffer covers a config load, not an outage — it must not grow into
    a memory leak when a workspace's config never arrives."""
    target = WorkspaceConnectorRouter()
    target.enable(refresh=lambda workspace_id: None)

    for index in range(telemetry_connectors._MAX_PENDING_SPANS + 50):
        target.route(FakeSpan(WS_A, **{"tamtree.run_id": str(index)}))

    target.apply(WS_A, [_config("a", WS_A)])
    _flush(target, WS_A)
    assert len(exporters["a"].spans) == telemetry_connectors._MAX_PENDING_SPANS


# --- health -------------------------------------------------------------------


def test_status_reports_per_connector_health(exporters: Collectors) -> None:
    target = _router(_config("a", WS_A), _config("b", WS_A, export_content=True))
    target.route(FakeSpan(WS_A))
    _flush(target, WS_A)

    rows = {row["id"]: row for row in target.status(WS_A)}
    assert rows["a"]["last_ok"] is True
    assert rows["a"]["spans_exported"] == 1
    assert rows["a"]["endpoint_host"] == "collector.example:4318"
    assert rows["b"]["export_content"] is True
    # Never the credential, never the full URL.
    assert "secret" not in str(rows)
    assert "/v1/traces" not in str(rows)


def test_an_error_message_cannot_leak_the_endpoint_path(
    exporters: Collectors,
) -> None:
    """An OTLP URL routinely carries a token in its path, and `last_error` is
    shown on the Settings page."""

    class LeakyExporter(FakeExporter):
        def export(self, spans: Any) -> Any:
            raise RuntimeError(
                "failed to POST https://collector.example:4318/v1/traces?token=sk-secret"
            )

    exporters.misbehave("leaky", LeakyExporter())
    target = _router(_config("leaky", WS_A))

    target.route(FakeSpan(WS_A))
    _flush(target, WS_A)

    error = target.status(WS_A)[0]["last_error"] or ""
    assert "sk-secret" not in error
    assert "collector.example:4318" in error


def test_a_filtered_span_still_encodes_as_otlp() -> None:
    """The proxy has to survive the *real* encoder, not just the fakes above.

    `_FilteredSpan` delegates by `__getattr__` rather than rebuilding a
    `ReadableSpan`, which is only safe while the encoder reads spans through
    public attributes. It does today — this test is what will notice if that
    ever stops being true.
    """
    from opentelemetry.exporter.otlp.proto.common._internal.trace_encoder import (
        encode_spans,
    )
    from opentelemetry.sdk.trace import ReadableSpan
    from opentelemetry.sdk.util.instrumentation import InstrumentationScope

    real = ReadableSpan(
        name="gen_ai.chat",
        context=SpanContext(
            trace_id=0x1234,
            span_id=0x5678,
            is_remote=False,
            trace_flags=TraceFlags(TraceFlags.SAMPLED),
        ),
        attributes={
            "gen_ai.prompt": "the customer's message",
            "gen_ai.usage.input_tokens": 7,
            "tamtree.workspace_id": WS_A,
        },
        status=Status(StatusCode.ERROR, "ValueError: bad@example.com"),
        start_time=1,
        end_time=2,
        instrumentation_scope=InstrumentationScope("tamtree.runs"),
    )

    # The cast is the assertion: the proxy is structural, not a `ReadableSpan`
    # subclass, and the encoder is fine with that because it only ever reads
    # public attributes.
    proxied = cast(Any, FilteredSpan(real))
    encoded = str(encode_spans([proxied]))

    assert "the customer's message" not in encoded
    assert "bad@example.com" not in encoded
    assert "gen_ai.usage.input_tokens" in encoded  # the metadata still ships
