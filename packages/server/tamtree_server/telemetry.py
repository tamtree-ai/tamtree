"""P9.5 observability (WS7, §5): OpenTelemetry traces + Prometheus metrics.

**Off by default (D7 — no phone-home).** Prometheus counters/histograms are
always live (they cost nothing until scraped), but no span *leaves the box*
until the operator names an exporter via env (`OTEL_TRACES_EXPORTER=console|otlp`
plus the standard `OTEL_EXPORTER_OTLP_ENDPOINT`). With no exporter configured
`_TRACER` stays `None` and every span call is a no-op.

**Replay-safe.** Emission is driven from `PostgresRunStore.transition_run`
(terminal) and `record_step`, which only ever run inside a Temporal *activity*
or an HTTP handler — never a workflow body — so recorded histories replay
unchanged (the §19 constraint the roadmap calls out).

**"A run is a trace, steps are spans."** A run executes across many activities
and worker processes, so there is no live parent span to propagate. Instead all
spans of a run share a trace id derived deterministically from the run id and
hang off one synthetic per-run root context: the run span and its step spans
land in a single trace keyed by the run. (v1: steps are siblings of the run
span under that synthetic root, not nested beneath it.)
"""

from __future__ import annotations

import hashlib
import logging
import time
from typing import TYPE_CHECKING, Any

from prometheus_client import Counter, Histogram

if TYPE_CHECKING:
    from tamtree_engine import StepRecord

logger = logging.getLogger("tamtree.telemetry")

# -- Prometheus metrics (always registered; the default registry backs /metrics) --

_RUNS = Counter("tamtree_runs_total", "Runs that reached a terminal status.", ["status"])
_RUN_DURATION = Histogram(
    "tamtree_run_duration_seconds",
    "Wall-clock duration of a completed run.",
    buckets=(0.5, 1, 2, 5, 10, 30, 60, 120, 300, 600, 1800),
)
_STEPS = Counter(
    "tamtree_steps_total",
    "Run steps recorded, by node type and terminal status.",
    ["node_type", "status"],
)
_TOKENS = Counter("tamtree_tokens_total", "LLM tokens consumed.", ["direction"])
_COST = Counter("tamtree_cost_usd_total", "Model + tool cost in USD.")

# CN6 (T3.2): Code-node package cache. `result` is hit (served warm), miss
# (built on this call), or failed (build errored). The hit rate is
# hit/(hit+miss); the histogram times only the builds (a hit is ~free).
_PKG_CACHE = Counter(
    "tamtree_code_package_cache_total",
    "Code-node package cache lookups, by outcome.",
    ["language", "result"],
)
_PKG_BUILD_DURATION = Histogram(
    "tamtree_code_package_build_seconds",
    "Wall-clock duration of a Code-node package cache build (install).",
    ["language"],
    buckets=(0.5, 1, 2, 5, 10, 20, 30, 45, 60),
)

_TERMINAL_STEP = frozenset({"succeeded", "failed", "skipped"})

# -- OpenTelemetry tracer (lazily configured; None ⇒ tracing is a no-op) --

_TRACER: Any = None
_CONFIGURED = False


def configure_telemetry(settings: Any, *, component: str) -> None:
    """Wire the OTel exporter once per process, at API/worker boot. A no-op
    unless the operator named an exporter (D7). Never raises — a broken
    telemetry config must not stop the app from booting."""
    global _TRACER, _CONFIGURED
    if _CONFIGURED:
        return
    _CONFIGURED = True
    kind = (getattr(settings, "otel_traces_exporter", "") or "").strip().lower()
    if kind in ("", "none"):
        return  # D7: no exporter ⇒ traces stay local no-ops
    try:
        from opentelemetry import trace
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter

        resource = Resource.create(
            {
                "service.name": getattr(settings, "otel_service_name", "tamtree"),
                "tamtree.component": component,
            }
        )
        provider = TracerProvider(resource=resource)
        if kind == "console":
            exporter: Any = ConsoleSpanExporter()
        else:  # "otlp"
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

            endpoint = getattr(settings, "otel_exporter_otlp_endpoint", "") or None
            exporter = OTLPSpanExporter(endpoint=endpoint) if endpoint else OTLPSpanExporter()
        provider.add_span_processor(BatchSpanProcessor(exporter))
        trace.set_tracer_provider(provider)
        _TRACER = trace.get_tracer("tamtree.runs")
        logger.info("otel traces enabled (exporter=%s, component=%s)", kind, component)
    except Exception:  # pragma: no cover - defensive: telemetry is never fatal
        logger.exception("otel setup failed; traces disabled")
        _TRACER = None


def _run_trace_ids(run_id: str) -> tuple[int, int]:
    """Deterministic (trace_id, synthetic-root span_id) for a run — so spans
    recorded from different activities/workers group into one trace without a
    live parent to propagate. Non-zero by OTel's validity rule."""
    digest = hashlib.sha256(run_id.encode()).digest()
    trace_id = int.from_bytes(digest[:16], "big") or 1
    root_span_id = int.from_bytes(digest[16:24], "big") or 1
    return trace_id, root_span_id


def _emit_span(
    run_id: str, name: str, attributes: dict[str, Any], start_ns: int, end_ns: int
) -> None:
    if _TRACER is None:
        return
    from opentelemetry.trace import (
        NonRecordingSpan,
        SpanContext,
        TraceFlags,
        set_span_in_context,
    )

    trace_id, root_span_id = _run_trace_ids(run_id)
    parent = SpanContext(
        trace_id=trace_id,
        span_id=root_span_id,
        is_remote=True,
        trace_flags=TraceFlags(TraceFlags.SAMPLED),
    )
    ctx = set_span_in_context(NonRecordingSpan(parent))
    span = _TRACER.start_span(name, context=ctx, start_time=start_ns, attributes=attributes)
    span.end(end_time=end_ns)


# -- emission seams (called from PostgresRunStore; all fail-soft) --


def record_step_finished(record: StepRecord) -> None:
    """One run step reached a terminal status: count it and, if tracing is on,
    emit a gen_ai span carrying the model/token/cost detail."""
    if record.status not in _TERMINAL_STEP:
        return
    try:
        _STEPS.labels(node_type=record.node_type, status=record.status).inc()
        if _TRACER is not None:
            end_ns = time.time_ns()
            start_ns = end_ns - (record.duration_ms or 0) * 1_000_000
            attrs: dict[str, Any] = {
                "tamtree.run_id": record.run_id,
                "tamtree.workspace_id": record.workspace_id,
                "tamtree.node_id": record.node_id,
                "tamtree.node_type": record.node_type,
                "tamtree.step_index": record.step_index,
                "tamtree.status": record.status,
                "tamtree.cost_usd": float(record.cost_usd),
                "gen_ai.usage.input_tokens": record.tokens_in,
                "gen_ai.usage.output_tokens": record.tokens_out,
            }
            if record.provider:
                attrs["gen_ai.system"] = record.provider
            if record.model:
                attrs["gen_ai.request.model"] = record.model
            _emit_span(record.run_id, record.node_type, attrs, start_ns, end_ns)
    except Exception:  # pragma: no cover - defensive
        logger.debug("step telemetry failed", exc_info=True)


def record_package_cache(language: str, result: str, duration_s: float | None = None) -> None:
    """CN6/T3.2 install telemetry: count a package-cache lookup by outcome
    (`hit` | `miss` | `failed`) and time the builds. Never raises — an
    observability counter must not be able to fail an install."""
    try:
        _PKG_CACHE.labels(language=language, result=result).inc()
        if result == "miss" and duration_s is not None:
            _PKG_BUILD_DURATION.labels(language=language).observe(duration_s)
    except Exception:  # pragma: no cover - defensive
        logger.debug("package cache telemetry failed", exc_info=True)


def record_run_finished(
    *,
    run_id: str,
    workspace_id: str,
    flow_id: str | None,
    status: str,
    duration_seconds: float | None,
    tokens_in: int,
    tokens_out: int,
    cost_usd: float,
) -> None:
    """A run reached a terminal status: the authoritative per-run rollup feeds
    the run counter, duration histogram and token/cost counters (once, from the
    committed run row — retry-safe), plus the run's root trace span."""
    try:
        _RUNS.labels(status=status).inc()
        if duration_seconds is not None and duration_seconds >= 0:
            _RUN_DURATION.observe(duration_seconds)
        if tokens_in:
            _TOKENS.labels(direction="input").inc(tokens_in)
        if tokens_out:
            _TOKENS.labels(direction="output").inc(tokens_out)
        if cost_usd:
            _COST.inc(cost_usd)
        if _TRACER is not None:
            end_ns = time.time_ns()
            start_ns = end_ns - int((duration_seconds or 0) * 1_000_000_000)
            attrs: dict[str, Any] = {
                "tamtree.run_id": run_id,
                "tamtree.workspace_id": workspace_id,
                "tamtree.status": status,
                "tamtree.cost_usd": cost_usd,
                "gen_ai.usage.input_tokens": tokens_in,
                "gen_ai.usage.output_tokens": tokens_out,
            }
            if flow_id:
                attrs["tamtree.flow_id"] = flow_id
            _emit_span(run_id, "run", attrs, start_ns, end_ns)
    except Exception:  # pragma: no cover - defensive
        logger.debug("run telemetry failed", exc_info=True)
