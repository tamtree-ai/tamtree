"""OB2-T12: the delivery plane for per-workspace trace export.

`telemetry.py` remains the single design record for *how a span is made* — its
docstring owns the deterministic-id scheme and the replay-safe emission rules.
This module owns only *where a finished span goes when the destination is a
workspace's, not the operator's*, which is a different problem with its own
hard property:

**Isolation is the accept-critical property.** One workspace's collector being
down, slow, or hostile must not delay another workspace's export, must not
block the run that produced the span, and must not take the process with it.
So every connector gets its own `BatchSpanProcessor` — its own bounded queue
and its own worker thread — and every export is wrapped in `ExportRecorder`,
which already swallows and records exporter failures. The operator's own
pipeline is untouched and unaware: it is registered as a separate processor on
the same provider, so nothing here can change what the operator's collector
receives.

**Content (OB2-D7) is stripped per consumer, not at emission.** w1 decided at
emission time whether prompt text went on the span at all, which was right when
there was exactly one destination. With fan-out there are several, each with
its own answer, so the span carries the text in-process and each consumer
filters:

* the **operator's** exporter still sees content only under
  `TAMTREE_OTEL_CONTENT` — bit-for-bit the w1 behaviour, and the reason
  `OperatorContentFilter` exists rather than trusting emission;
* a **connector** sees it only when its own `export_content` is set;
* and none of this can conjure text that was never captured — the body only
  exists if the workspace turned prompt capture on (OB-T2), so "workspace
  capture must be on" is enforced by there being nothing to export otherwise.

**Config is polled, not pushed.** A connector edit reaches every API and worker
process within `REFRESH_SECONDS`; the UI says so, because a silent minute of
"why is nothing arriving" is worse than the wait. A workspace whose spans
appear before its config has loaded is refreshed immediately rather than at the
next tick, and its spans wait in a small bounded buffer instead of being lost.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any, cast
from urllib.parse import urlparse

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_plugin_sdk.http_client import EgressPolicyError, check_egress_host

from tamtree_server.observability_presets import PRESETS, build_headers
from tamtree_server.telemetry import ExportRecorder, endpoint_host

__all__ = [
    "CONTENT_ATTRIBUTES",
    "ConnectorConfig",
    "WorkspaceConnectorRouter",
    "WorkspaceRoutingSpanProcessor",
    "load_workspace_connectors",
    "router",
    "start_connector_refresh",
]

logger = logging.getLogger(__name__)

#: Span attributes that carry user text. Everything else on a Tamtree span is
#: metadata — ids, timings, token counts, verdicts — and rides to every
#: destination. Kept beside the emitters that set them (`telemetry.py`).
CONTENT_ATTRIBUTES = frozenset(
    {
        "gen_ai.prompt",
        "gen_ai.completion",
        "tamtree.tool.result_summary",
    }
)

#: How long a process may use a cached connector set before reloading it.
REFRESH_SECONDS = 60.0

#: Spans held for a workspace whose config has not loaded yet. Small on
#: purpose: this covers the seconds between a process's first span for a
#: workspace and its first config load, not an outage.
_MAX_PENDING_SPANS = 200


@dataclass(frozen=True)
class ConnectorConfig:
    """One resolved destination. `headers` holds decrypted credential material
    — never logged, never returned by an API, never put in an audit row."""

    id: str
    workspace_id: str
    name: str
    preset: str
    endpoint: str
    headers: dict[str, str] = field(repr=False, default_factory=dict)
    export_content: bool = False
    #: Changes whenever anything that shapes the exporter changes, so a tick
    #: that finds nothing new tears nothing down (and re-decrypts nothing).
    fingerprint: str = ""

    def __post_init__(self) -> None:  # pragma: no cover - trivial
        object.__setattr__(self, "headers", dict(self.headers))


class _FilteredSpan:
    """A read-only view of a span with its content attributes removed.

    A proxy rather than a copy: `ReadableSpan` is the SDK's own type and
    rebuilding one would mean tracking every field it grows. Delegation keeps
    this correct as the SDK moves, and the two things we override are the two
    that can carry user text — the attributes, and the status *description*
    (an error string routinely quotes the input that caused it, which is why
    w1 gated it on the content flag in the first place).
    """

    __slots__ = ("_attributes", "_span")

    def __init__(self, span: Any) -> None:
        self._span = span
        attributes = dict(getattr(span, "attributes", None) or {})
        self._attributes = {
            key: value for key, value in attributes.items() if key not in CONTENT_ATTRIBUTES
        }

    def __getattr__(self, name: str) -> Any:
        return getattr(self._span, name)

    @property
    def attributes(self) -> dict[str, Any]:
        return self._attributes

    @property
    def status(self) -> Any:
        status = self._span.status
        description = getattr(status, "description", None)
        if not description:
            return status
        from opentelemetry.trace import Status

        return Status(status_code=status.status_code)


def _filtered(span: Any, *, allow_content: bool) -> Any:
    if allow_content:
        return span
    return _FilteredSpan(span)


def build_connector_exporter(config: ConnectorConfig) -> Any:
    """The one place a connector becomes a live OTLP exporter.

    A named function rather than an inline construction so a test can put a
    fake collector behind it — the routing and isolation properties are the
    point, and neither should need a network."""
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

    return OTLPSpanExporter(endpoint=config.endpoint, headers=dict(config.headers))


class ConnectorRuntime:
    """One connector's live pipeline: exporter → recorder → its own queue."""

    def __init__(self, config: ConnectorConfig) -> None:
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        self.config = config
        exporter = build_connector_exporter(config)
        self.recorder = ExportRecorder(
            _SanitisedExporter(exporter, endpoint=config.endpoint),
            kind=config.preset,
            endpoint=endpoint_host(config.endpoint),
        )
        # Its own processor — and therefore its own queue and worker thread —
        # so a collector that hangs holds up nothing but its own backlog.
        self._processor = BatchSpanProcessor(self.recorder)  # type: ignore[arg-type]

    def on_end(self, span: Any) -> None:
        try:
            self._processor.on_end(_filtered(span, allow_content=self.config.export_content))
        except Exception:  # pragma: no cover - defensive: never touch the caller
            logger.debug("connector enqueue failed", exc_info=True)

    def force_flush(self, timeout_millis: int = 5_000) -> bool:
        try:
            return bool(self._processor.force_flush(timeout_millis))
        except Exception:  # pragma: no cover - defensive
            return False

    def shutdown(self) -> None:
        try:
            shutdown = cast(Any, self._processor).shutdown
            shutdown()
        except Exception:  # pragma: no cover - defensive
            logger.debug("connector shutdown failed", exc_info=True)

    def status(self) -> dict[str, Any]:
        recorder = self.recorder
        return {
            "id": self.config.id,
            "name": self.config.name,
            "preset": self.config.preset,
            "endpoint_host": recorder.endpoint,
            "export_content": self.config.export_content,
            "last_export_at": recorder.last_export_at,
            "last_ok": recorder.last_ok,
            "last_error": recorder.last_error,
            "spans_exported": recorder.spans_exported,
        }


#: Any http(s) URL in an exporter's error message. Used to cut one down to its
#: origin before the message is shown to anyone.
_URL_IN_TEXT = re.compile(r"https?://[^\s'\"<>]+")


class _SanitisedExporter:
    """Wraps an exporter so a failure message can never carry a URL's path or
    query — an OTLP endpoint routinely embeds a token in either, and
    `last_error` is shown on the Settings page.

    Every URL in the message is cut to `scheme://host[:port]`, not just this
    connector's own: a transport error may quote a redirect target, and the
    rule that matters is "no URL tail reaches a reader", not "no *known* URL
    tail does".
    """

    def __init__(self, exporter: Any, *, endpoint: str) -> None:
        self._exporter = exporter
        self._endpoint = endpoint
        self._host = endpoint_host(endpoint)

    def export(self, spans: Any) -> Any:
        try:
            return self._exporter.export(spans)
        except Exception as error:
            raise RuntimeError(self._scrub(str(error))) from None

    def _scrub(self, message: str) -> str:
        def _origin(match: re.Match[str]) -> str:
            parsed = urlparse(match.group(0))
            return f"{parsed.scheme}://{parsed.netloc}" if parsed.netloc else "the collector"

        return _URL_IN_TEXT.sub(_origin, message)

    def shutdown(self) -> None:
        self._exporter.shutdown()

    def force_flush(self, timeout_millis: int = 30_000) -> bool:
        flush = getattr(self._exporter, "force_flush", None)
        return bool(flush(timeout_millis)) if flush is not None else True


class WorkspaceConnectorRouter:
    """Routes finished spans to the connectors of the workspace that made them.

    Process-global, like the tracer itself. Every method here runs on the OTel
    span path or a background refresh, so nothing in it may block on I/O: the
    database is touched only by `load_workspace_connectors`, awaited on the
    application's own loop.
    """

    def __init__(self) -> None:
        self._runtimes: dict[str, tuple[ConnectorRuntime, ...]] = {}
        self._loaded_at: dict[str, float] = {}
        self._pending: dict[str, list[Any]] = {}
        self._refresh: Any = None  # callable(workspace_id) scheduled by the app
        self._enabled = False

    # -- span path ------------------------------------------------------------

    def route(self, span: Any) -> None:
        workspace_id = str(
            (getattr(span, "attributes", None) or {}).get("tamtree.workspace_id", "")
        )
        if not self._enabled or not workspace_id:
            return
        runtimes = self._runtimes.get(workspace_id)
        if runtimes is None:
            # First span this process has seen for the workspace: hold it and
            # ask for a load now rather than waiting for the next tick.
            self._hold(workspace_id, span)
            self._request_refresh(workspace_id)
            return
        if self._stale(workspace_id):
            self._request_refresh(workspace_id)
        for runtime in runtimes:
            runtime.on_end(span)

    def _hold(self, workspace_id: str, span: Any) -> None:
        pending = self._pending.setdefault(workspace_id, [])
        if len(pending) < _MAX_PENDING_SPANS:
            pending.append(span)

    def _stale(self, workspace_id: str) -> bool:
        return (time.monotonic() - self._loaded_at.get(workspace_id, 0.0)) > REFRESH_SECONDS

    def _request_refresh(self, workspace_id: str) -> None:
        refresh = self._refresh
        if refresh is None:
            return
        # Marked loaded *now* so a burst of spans asks once, not once per span.
        self._loaded_at[workspace_id] = time.monotonic()
        try:
            refresh(workspace_id)
        except Exception:  # pragma: no cover - defensive
            logger.debug("connector refresh scheduling failed", exc_info=True)

    def wants_content(self, workspace_id: str) -> bool:
        """Whether any connector for this workspace asked for prompt text.

        The emitters call this to decide whether to *attach* content at all;
        each consumer then strips it per its own rule. A workspace whose config
        has not loaded yet answers False — the next span, a moment later, will
        carry it."""
        return any(
            runtime.config.export_content for runtime in self._runtimes.get(workspace_id, ())
        )

    # -- config ---------------------------------------------------------------

    def enable(self, *, refresh: Any) -> None:
        """Turn routing on and give the router a way to ask for a config load.
        `refresh` is a plain callable taking a workspace id — the caller owns
        how it reaches its event loop."""
        self._enabled = True
        self._refresh = refresh

    @property
    def enabled(self) -> bool:
        return self._enabled

    def apply(self, workspace_id: str, configs: Iterable[ConnectorConfig]) -> None:
        """Replace one workspace's connector set.

        Runtimes whose fingerprint is unchanged are kept — rebuilding one would
        drop whatever is in its queue and re-decrypt a credential for nothing.
        """
        existing = {
            runtime.config.fingerprint: runtime for runtime in self._runtimes.get(workspace_id, ())
        }
        kept: list[ConnectorRuntime] = []
        for config in configs:
            runtime = existing.pop(config.fingerprint, None)
            if runtime is None:
                try:
                    runtime = ConnectorRuntime(config)
                except Exception:
                    logger.exception("connector %s could not be built; skipped", config.id)
                    continue
            kept.append(runtime)
        for stale in existing.values():
            stale.shutdown()
        self._runtimes[workspace_id] = tuple(kept)
        self._loaded_at[workspace_id] = time.monotonic()
        self._drain_pending(workspace_id)

    def _drain_pending(self, workspace_id: str) -> None:
        held = self._pending.pop(workspace_id, [])
        for span in held:
            for runtime in self._runtimes.get(workspace_id, ()):
                runtime.on_end(span)

    def known_workspaces(self) -> tuple[str, ...]:
        """Workspaces this process has loaded or is holding spans for — the set
        the periodic refresh walks, so polling is proportional to activity
        rather than to how many tenants exist."""
        return tuple({*self._runtimes, *self._pending})

    # -- health ---------------------------------------------------------------

    def status(self, workspace_id: str) -> list[dict[str, Any]]:
        return [runtime.status() for runtime in self._runtimes.get(workspace_id, ())]

    def force_flush(self, workspace_id: str, connector_id: str | None = None) -> None:
        for runtime in self._runtimes.get(workspace_id, ()):
            if connector_id is None or runtime.config.id == connector_id:
                runtime.force_flush()

    def shutdown(self) -> None:
        for runtimes in self._runtimes.values():
            for runtime in runtimes:
                runtime.shutdown()
        self._runtimes.clear()
        self._pending.clear()
        self._loaded_at.clear()


#: Process-global, like the tracer. Tests build their own.
router = WorkspaceConnectorRouter()


class WorkspaceRoutingSpanProcessor:
    """Registered *alongside* the operator's processor, never in place of it.

    Structurally typed rather than subclassed, for the same reason
    `ExportRecorder` is: this package imports OpenTelemetry lazily, so there is
    no SDK base class to inherit from at definition time.
    """

    def __init__(self, target: WorkspaceConnectorRouter | None = None) -> None:
        self._router = target or router

    def on_start(self, span: Any, parent_context: Any = None) -> None:
        return None

    def on_end(self, span: Any) -> None:
        try:
            self._router.route(span)
        except Exception:  # pragma: no cover - defensive: never fail a run
            logger.debug("workspace span routing failed", exc_info=True)

    def shutdown(self) -> None:
        self._router.shutdown()

    def force_flush(self, timeout_millis: int = 30_000) -> bool:
        return True


class OperatorContentFilter:
    """The operator's half of the content split.

    w1 decided at emission time; with fan-out the span carries the text
    in-process, so this restores the operator's exact wire behaviour — nothing
    reaches the operator's collector unless `TAMTREE_OTEL_CONTENT` is set.
    """

    def __init__(self, exporter: Any) -> None:
        self._exporter = exporter

    def export(self, spans: Any) -> Any:
        from tamtree_server.telemetry import otel_content_enabled

        if otel_content_enabled():
            return self._exporter.export(spans)
        return self._exporter.export([_FilteredSpan(span) for span in spans])

    def shutdown(self) -> None:
        self._exporter.shutdown()

    def force_flush(self, timeout_millis: int = 30_000) -> bool:
        flush = getattr(self._exporter, "force_flush", None)
        return bool(flush(timeout_millis)) if flush is not None else True


# -- loading ------------------------------------------------------------------


_CONNECTOR_QUERY = text(
    """
    SELECT c.id, c.name, c.preset, c.endpoint, c.options, c.export_content,
           c.credential_id, c.updated_at,
           cr.updated_at AS credential_updated_at
      FROM observability_connectors c
      LEFT JOIN credentials cr ON cr.id = c.credential_id
     WHERE c.workspace_id = :ws AND c.enabled
     ORDER BY c.created_at
    """
)


async def load_workspace_connectors(
    engine: AsyncEngine, workspace_id: str, *, credentials: Any, block_private: bool
) -> list[ConnectorConfig]:
    """Read one workspace's enabled connectors and resolve them to destinations.

    Everything that can refuse a connector refuses it *here*, where a failure
    costs one destination rather than the process: an unknown preset, an
    endpoint the egress policy now rejects (the config-time check is TOCTOU —
    a hostname's answer can change), a credential that has been deleted.
    """
    async with engine.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
        )
        rows = (await conn.execute(_CONNECTOR_QUERY, {"ws": workspace_id})).fetchall()

    configs: list[ConnectorConfig] = []
    for row in rows:
        preset = PRESETS.get(row.preset)
        if preset is None:
            logger.warning("connector %s names unknown preset %r; skipped", row.id, row.preset)
            continue
        endpoint = str(row.endpoint or "")
        if not await _endpoint_still_allowed(endpoint, block_private=block_private):
            continue
        payload: dict[str, str] = {}
        if row.credential_id is not None:
            try:
                payload = await credentials.get(workspace_id, str(row.credential_id))
            except Exception:
                # A deleted or unreadable credential stops this connector
                # rather than sending its spans unauthenticated.
                logger.warning("connector %s credential unavailable; skipped", row.id)
                continue
        configs.append(
            ConnectorConfig(
                id=str(row.id),
                workspace_id=workspace_id,
                name=str(row.name),
                preset=str(row.preset),
                endpoint=endpoint,
                headers=build_headers(preset, payload, dict(row.options or {})),
                export_content=bool(row.export_content),
                fingerprint=(
                    f"{row.id}:{row.updated_at.isoformat()}:"
                    f"{row.credential_updated_at.isoformat() if row.credential_updated_at else '-'}"
                ),
            )
        )
    return configs


async def _endpoint_still_allowed(endpoint: str, *, block_private: bool) -> bool:
    parsed = urlparse(endpoint)
    host = parsed.hostname or ""
    if not host:
        return False
    try:
        await check_egress_host(
            host,
            parsed.port or (443 if parsed.scheme == "https" else 80),
            block_private=block_private,
        )
    except EgressPolicyError as error:
        logger.warning("connector endpoint %s is blocked: %s", endpoint_host(endpoint), error)
        return False
    return True


def start_connector_refresh(
    engine: AsyncEngine,
    *,
    credentials: Any,
    block_private: bool,
    target: WorkspaceConnectorRouter | None = None,
) -> asyncio.Task[None]:
    """Wire the router to this process's event loop and keep it fresh.

    Returns the periodic task so the caller can cancel it at shutdown. The
    per-workspace refresh the span path asks for is scheduled onto the same
    loop with `call_soon_threadsafe`, because `on_end` runs on OTel's thread.
    """
    active = target or router
    loop = asyncio.get_running_loop()
    in_flight: set[str] = set()

    async def _load(workspace_id: str) -> None:
        try:
            configs = await load_workspace_connectors(
                engine, workspace_id, credentials=credentials, block_private=block_private
            )
            active.apply(workspace_id, configs)
        except Exception:
            logger.exception("loading connectors for workspace %s failed", workspace_id)
        finally:
            in_flight.discard(workspace_id)

    def _schedule(workspace_id: str) -> None:
        if workspace_id in in_flight:
            return
        in_flight.add(workspace_id)
        loop.call_soon_threadsafe(lambda: loop.create_task(_load(workspace_id)))

    active.enable(refresh=_schedule)

    async def _tick() -> None:
        while True:
            await asyncio.sleep(REFRESH_SECONDS)
            for workspace_id in active.known_workspaces():
                await _load(workspace_id)

    global _REFRESH_TASK
    # Held: a bare `create_task` result is only weakly referenced by the loop,
    # so without this the refresher can be garbage-collected mid-flight.
    _REFRESH_TASK = loop.create_task(_tick())
    return _REFRESH_TASK


#: The periodic refresher, kept alive for the life of the process.
_REFRESH_TASK: asyncio.Task[None] | None = None
