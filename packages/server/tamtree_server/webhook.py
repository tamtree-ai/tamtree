"""P3.2 webhook ingress (§11.2 `POST /webhook/{path}`, the §18.2 webhook
role): the one public, unauthenticated trigger surface. Routes by the
`webhooks` path registry (RLS: the 0004 `app.webhook_path` policy makes
exactly the requested row readable before any workspace context exists),
persists the inbound request as the run's trigger items — auth headers
stripped — and starts the *published* flow version (§6.2).

Respond modes (per the trigger node's `respond` param):
- `immediately` — 202 with the run id and a poll URL.
- `when_finished` — wait up to the flow's `sync_timeout_ms` for a terminal
  status and answer with the last step's output; fall back to 202 + poll
  URL on timeout.
"""

import asyncio
import contextlib
import json
import logging
from typing import Any

from fastapi import APIRouter, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tamtree_engine import TERMINAL_STATUSES, PipelineWorkflow, RunInput, trigger_input_key
from tamtree_engine.filtering import evaluate_item_filter
from tamtree_sdk.hooks import WorkspaceContext
from tamtree_sdk.ids import uuid7
from temporalio.exceptions import WorkflowAlreadyStartedError

from tamtree_server.audit import record_audit
from tamtree_server.events import TERMINAL_EVENTS
from tamtree_server.runstore import CREW_TRIGGER_REFUSED, write_trigger_state
from tamtree_server.studio import _tx
from tamtree_server.v1 import ApiError, DepsDep, V1Deps, check_budget, check_concurrency

__all__ = ["webhook_router"]

logger = logging.getLogger(__name__)

webhook_router = APIRouter()

# Inbound credentials never become run data (P3.2 build rule): callers
# authenticate the *webhook*, not the flow's downstream steps.
STRIPPED_HEADERS = frozenset({"authorization", "cookie", "proxy-authorization", "x-api-key"})


def _redacted_sample(item: dict[str, Any]) -> dict[str, Any]:
    """The stored `last_sample` for a webhook fire (P12.2 TR10e).

    `_trigger_item` has already dropped `STRIPPED_HEADERS` from the item the run
    receives, so this re-strip is a guard, not the strip: the sample is read
    back by the health API and the editor, and a future change to the item
    shape must not be able to turn auth material into stored, displayed data.
    """
    payload = dict(item.get("json") or {})
    headers = payload.get("headers")
    if isinstance(headers, dict):
        payload["headers"] = {
            name: value for name, value in headers.items() if name.lower() not in STRIPPED_HEADERS
        }
    return {"item": payload}


async def _record_fire(
    deps: V1Deps,
    workspace_id: str,
    trigger_id: str | None,
    *,
    status: str,
    sample: dict[str, Any] | None = None,
    error: str | None = None,
    filtered_delta: int = 0,
) -> None:
    """P12.2 TR10e: record the fire on the trigger's health row — best-effort,
    its own transaction, swallowing every failure (I8).

    By the time this runs the ingress has already admitted the run and started
    its workflow. Letting a health write 500 the response would tell the caller
    their delivery failed when it did not, and a well-behaved caller would then
    redeliver: observability must never rewrite the outcome it observes (P7.6).
    """
    if trigger_id is None:
        return
    try:
        async with _tx(deps, workspace_id) as conn:
            await write_trigger_state(
                conn,
                trigger_id,
                status=status,
                sample=sample,
                error=error,
                fired_delta=1 if status == "ok" else 0,
                filtered_delta=filtered_delta,
            )
    except Exception:
        logger.warning("webhook trigger_state health write failed", exc_info=True)


def _accepted(run_id: str, status: str) -> JSONResponse:
    return JSONResponse(
        {"run_id": run_id, "status": status, "poll_url": f"/v1/runs/{run_id}"},
        status_code=202,
    )


async def _run_status(deps: V1Deps, workspace_id: str, run_id: str) -> str:
    async with _tx(deps, workspace_id) as conn:
        status = (
            await conn.execute(text("SELECT status FROM runs WHERE id = :id"), {"id": run_id})
        ).scalar_one()
    return str(status)


async def _wait_terminal(deps: V1Deps, workspace_id: str, run_id: str, timeout_ms: int) -> bool:
    """§6.10 sync wait, workspace-scoped (the run lives in the webhook's
    workspace, not `deps.workspace_id`). Mirrors `/v1`'s wait: check
    Postgres, then follow the event stream (replay-from-0 closes the
    subscribe race by construction)."""
    if timeout_ms <= 0 or deps.events is None:
        return False
    try:
        async with asyncio.timeout(timeout_ms / 1000):
            if await _run_status(deps, workspace_id, run_id) in TERMINAL_STATUSES:
                return True
            async for _entry_id, event in deps.events.subscribe(run_id):
                if event.event in TERMINAL_EVENTS:
                    return True
    except TimeoutError:
        return False
    return await _run_status(deps, workspace_id, run_id) in TERMINAL_STATUSES


async def _trigger_item(request: Request) -> dict[str, Any]:
    raw = await request.body()
    body: Any
    try:
        body = json.loads(raw) if raw else None
    except ValueError:
        body = raw.decode("utf-8", errors="replace")
    headers = {
        name.lower(): value
        for name, value in request.headers.items()
        if name.lower() not in STRIPPED_HEADERS
    }
    return {
        "json": {"headers": headers, "query": dict(request.query_params), "body": body},
        "binary": None,
    }


async def _admit_run(
    deps: V1Deps,
    *,
    workspace_id: str,
    flow_id: str,
    flow: Any,
    path: str,
    run_id: str,
    input_ref: str,
    idempotency_key: str | None,
) -> tuple[str, str] | None:
    """Admit and insert the webhook run in one workspace-scoped transaction:
    budget gate (402), concurrency gate (429), then the run row + SEC-H1 audit.
    Returns the original run's (id, status) when a concurrent redelivery won the
    idempotency race, None when this delivery's run was inserted. Raises the
    gates' `ApiError` — the caller records `skipped` health around it."""
    async with _tx(deps, workspace_id) as conn:
        await check_budget(conn, workspace_id)  # P4.9: 402 before the INSERT
        await check_concurrency(conn, workspace_id)  # P9.7: 429, same transaction as the INSERT
        try:
            async with conn.begin_nested():  # keep the outer tx usable on conflict
                await conn.execute(
                    text(
                        "INSERT INTO runs (id, workspace_id, flow_id, flow_version, status,"
                        " trigger_type, input_ref, idempotency_key)"
                        " VALUES (:id, :ws, :flow_id, :version, 'queued', 'webhook',"
                        " :input_ref, :key)"
                    ),
                    {
                        "id": run_id,
                        "ws": workspace_id,
                        "flow_id": flow_id,
                        "version": int(flow.version),
                        "input_ref": input_ref,
                        "key": idempotency_key,
                    },
                )
                # SEC-H1 run trigger, atomic with the run row (inside the nested
                # block so a racing duplicate rolls it back too). The caller is
                # anonymous by design — the webhook path itself is the principal.
                await record_audit(
                    conn,
                    WorkspaceContext(
                        workspace_id=workspace_id,
                        principal=f"webhook:{path}",
                        role=None,
                        scopes=[],
                    ),
                    action="run.trigger",
                    target_type="flow",
                    target_id=flow_id,
                    metadata={"run_id": run_id, "trigger": "webhook", "path": path},
                )
        except IntegrityError:  # concurrent redelivery raced us: hand back the original
            original = (
                await conn.execute(
                    text(
                        "SELECT id, status FROM runs"
                        " WHERE workspace_id = :ws AND idempotency_key = :key"
                    ),
                    {"ws": workspace_id, "key": idempotency_key},
                )
            ).first()
            if original is None:
                raise
            return (str(original.id), str(original.status))
    return None


@webhook_router.post("/webhook/{path}")
async def receive_webhook(path: str, request: Request, deps: DepsDep) -> Response:
    if deps.object_store is None:
        raise ApiError(500, "internal", "object store is unavailable")
    if deps.temporal is None:
        raise ApiError(500, "internal", "temporal is unavailable")

    not_found = ApiError(404, "not_found", "no webhook is registered at this path")
    async with deps.db.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.webhook_path', :path, true)"), {"path": path}
        )
        hook = (
            await conn.execute(
                text("SELECT workspace_id, flow_id FROM webhooks WHERE path = :path"),
                {"path": path},
            )
        ).first()
    if hook is None:
        raise not_found
    workspace_id, flow_id = str(hook.workspace_id), str(hook.flow_id)

    async with _tx(deps, workspace_id) as conn:
        flow = (
            await conn.execute(
                text(
                    "SELECT f.task_queue, f.sync_timeout_ms, f.is_active, f.flow_type, v.version"
                    " FROM flows f JOIN flow_versions v ON v.id = f.active_version_id"
                    " WHERE f.id = :id"
                ),
                {"id": flow_id},
            )
        ).first()
        if flow is None or not flow.is_active:
            raise not_found  # registrations are deleted on deactivate; belt and braces
        trigger_rows = (
            await conn.execute(
                text("SELECT id, config FROM triggers WHERE flow_id = :id AND type = 'webhook'"),
                {"id": flow_id},
            )
        ).all()
    respond = "immediately"
    trigger_id: str | None = None
    idempotency_header: str | None = None
    filter_expr = ""
    for row in trigger_rows:
        config = row.config or {}
        if config.get("path") == path:
            respond = config.get("respond") or "immediately"
            trigger_id = str(row.id)
            header = config.get("idempotency_header")
            idempotency_header = header if isinstance(header, str) and header.strip() else None
            filter_expr = str(config.get("filter") or "")

    if str(flow.flow_type) == "crew":
        # CV5 belt-and-braces: a published crew cannot register a webhook
        # (validate_flow forbids it), so this only fires for an out-of-band row.
        # Refuse before any run/object write and record it on the health row —
        # never start a PipelineWorkflow the crew has no shape to run.
        await _record_fire(
            deps, workspace_id, trigger_id, status="refused", error=CREW_TRIGGER_REFUSED
        )
        raise not_found

    # TR10c: Stripe-style redelivery. When the trigger names an idempotency
    # header and the caller sends it, key the run on the (trigger, value) pair —
    # trigger-scoped, so the same value across workspaces stays two runs (I1).
    idempotency_key: str | None = None
    if idempotency_header and trigger_id is not None:
        header_value = request.headers.get(idempotency_header)
        if header_value:
            idempotency_key = f"whk-{trigger_id}-{header_value}"

    if idempotency_key is not None:
        # A duplicate returns the *original* run in the normal envelope — the
        # caller cannot tell it was a redelivery, and no second run starts.
        async with _tx(deps, workspace_id) as conn:
            original = (
                await conn.execute(
                    text(
                        "SELECT id, status FROM runs"
                        " WHERE workspace_id = :ws AND idempotency_key = :key"
                    ),
                    {"ws": workspace_id, "key": idempotency_key},
                )
            ).first()
        if original is not None:
            return _accepted(str(original.id), str(original.status))

    item = await _trigger_item(request)

    # TR10b: judge the request before spending anything on it — no run row, no
    # object write, no workflow. The filter reads the item's `json` payload,
    # which is what `$json` means to every other §6.7 expression, rather than
    # the item envelope around it. A filtered delivery is a success from the
    # caller's side — we received it and decided it was not interesting — so it
    # answers 200, not 202: there is no run to poll for.
    verdict = evaluate_item_filter(filter_expr, item["json"])
    if not verdict.passes:
        await _record_fire(deps, workspace_id, trigger_id, status="filtered", filtered_delta=1)
        return JSONResponse({"filtered": True}, status_code=200)

    run_id = str(uuid7())
    input_ref = trigger_input_key(workspace_id, run_id)
    await deps.object_store.put_json(input_ref, {"main": [item]})
    duplicate: tuple[str, str] | None = None
    try:
        duplicate = await _admit_run(
            deps,
            workspace_id=workspace_id,
            flow_id=flow_id,
            flow=flow,
            path=path,
            run_id=run_id,
            input_ref=input_ref,
            idempotency_key=idempotency_key,
        )
    except ApiError as gate:
        # P12.2 TR10e: a budget/quota rejection has an HTTP surface (the 402/429
        # this re-raises) — but the *caller* sees that, not the flow's author.
        # Mirror the schedule/poll paths' `skipped` so the health panel stops
        # reading "Working" while every delivery is being turned away. Recorded
        # after the rolled-back admission tx, never inside it.
        if gate.status in (402, 429):
            await _record_fire(deps, workspace_id, trigger_id, status="skipped")
        raise
    if duplicate is not None:
        return _accepted(*duplicate)
    with contextlib.suppress(WorkflowAlreadyStartedError):  # idempotent retry
        await deps.temporal.start_workflow(
            PipelineWorkflow.run,
            RunInput(
                run_id=run_id,
                flow_id=flow_id,
                flow_version=int(flow.version),
                workspace_id=workspace_id,
            ),
            id=f"run-{run_id}",
            task_queue=str(flow.task_queue),
        )
    # The fire is committed and started: record it before answering, on both
    # respond modes (`when_finished` blocks for the run below, and health is
    # about the *fire*, not the run's outcome — runs have their own surface).
    # `verdict.error` carries a broken filter's message: the item was let
    # through (fail open), and this is what makes the mistake findable.
    await _record_fire(
        deps,
        workspace_id,
        trigger_id,
        status="ok",
        sample=_redacted_sample(item),
        error=verdict.error,
    )

    if respond != "when_finished":
        return _accepted(run_id, "queued")

    finished = await _wait_terminal(deps, workspace_id, run_id, int(flow.sync_timeout_ms))
    async with _tx(deps, workspace_id) as conn:
        run = (
            await conn.execute(
                text("SELECT status, error FROM runs WHERE id = :id"), {"id": run_id}
            )
        ).first()
        last_step = (
            await conn.execute(
                text(
                    "SELECT output_ref FROM run_steps WHERE run_id = :id"
                    " AND output_ref IS NOT NULL ORDER BY step_index DESC LIMIT 1"
                ),
                {"id": run_id},
            )
        ).first()
    if not finished or run is None:
        return _accepted(run_id, str(run.status) if run is not None else "queued")
    if str(run.status) != "succeeded":
        raise ApiError(
            500,
            "internal",
            "the flow run failed",
            detail={"run_id": run_id, "status": str(run.status), "error": run.error},
        )
    output: list[Any] = []
    if last_step is not None and last_step.output_ref:
        doc = await deps.object_store.get_json(str(last_step.output_ref))
        if isinstance(doc, dict):
            output = [item.get("json") for item in doc.get("main", [])]
    return JSONResponse({"run_id": run_id, "status": "succeeded", "output": output})
