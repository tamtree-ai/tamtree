"""P7.3 evals surface (`/api/eval-suites`) — WS4 suite + case CRUD.

A suite is a named bundle of cases; a case is an input plus a list of
assertions from the WS4 catalog. Assertions are validated against
`tamtree_evals`'s discriminated union (`parse_assertions`) at the API layer
and the *normalized* form is stored in jsonb. The suite's judge model comes
from its own `judge_profile_name` (overriding the workspace-wide
`eval_judge_model_profile` setting, managed here via
`GET/PUT /api/eval-suites/judge-profile`, mirroring the guardrails surface).

Cases can be seeded from a real run
(`POST /api/eval-suites/{suite}/cases/from-run/{run}`): the run's input
payload becomes the case input and its rendered answer becomes the reference
for a default `judge` assertion.
"""

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection
from tamtree_evals import parse_assertions
from tamtree_kernel.ids import uuid7

from tamtree_server.auth import WorkspaceDep, require_workspace
from tamtree_server.v1 import ApiError, DepsDep, V1Deps, check_budget

__all__ = ["evals_router"]

evals_router = APIRouter(prefix="/api/eval-suites", dependencies=[Depends(require_workspace)])

_JUDGE_SETTING = "eval_judge_model_profile"
ONLINE_SAMPLE_PCT_SETTING = "online_eval_sample_pct"
ONLINE_DRIFT_DELTA_SETTING = "online_eval_drift_delta"


@asynccontextmanager
async def _tx(deps: V1Deps, workspace_id: str) -> AsyncIterator[AsyncConnection]:
    async with deps.db.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
            {"workspace_id": workspace_id},
        )
        yield conn


# -- schemas ----------------------------------------------------------------


class EvalSuiteOut(BaseModel):
    id: str
    name: str
    description: str
    judge_profile_name: str | None
    case_count: int
    # 'standard' | 'policy_compliance' (0027). A policy suite is what the
    # publish gate auto-attaches once the workspace has a mandatory policy —
    # and only if it has cases, since `gate_suites` skips empty suites. The
    # policy detail page reads both to state the real gate status.
    kind: str = "standard"


class EvalSuitePage(BaseModel):
    items: list[EvalSuiteOut]


class EvalSuiteCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    judge_profile_name: str | None = None


class EvalSuiteUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    judge_profile_name: str | None = None


class EvalCaseOut(BaseModel):
    id: str
    suite_id: str
    name: str
    input: dict[str, Any]
    assertions: list[Any]
    weight: float
    source: str
    source_run_id: str | None


class EvalCasePage(BaseModel):
    items: list[EvalCaseOut]


class EvalCaseCreate(BaseModel):
    name: str = ""
    input: dict[str, Any] = Field(default_factory=dict)
    assertions: list[Any] = Field(default_factory=list)
    weight: float = Field(default=1, gt=0)


class EvalCaseUpdate(BaseModel):
    name: str | None = None
    input: dict[str, Any] | None = None
    assertions: list[Any] | None = None
    weight: float | None = Field(default=None, gt=0)


class SeedFromRun(BaseModel):
    name: str = ""
    assertions: list[Any] | None = None
    # P7.7 per-step seeding: judge against this run step's output instead of
    # the run's final output (steps are keyed by (run_id, node_id)).
    node_id: str | None = None


class JudgeProfileOut(BaseModel):
    profile_name: str | None


class OnlineEvalConfig(BaseModel):
    sample_pct: float = Field(default=0, ge=0, le=100)
    drift_delta: float = Field(default=0.1, gt=0, le=1)


class EvalRunCreate(BaseModel):
    flow_id: str


class EvalRunOut(BaseModel):
    id: str
    suite_id: str
    flow_id: str
    flow_version: int
    status: str
    score: float | None
    error: str | None
    created_at: datetime
    completed_at: datetime | None


class EvalRunDetail(EvalRunOut):
    results: list[Any] = Field(default_factory=list)


class EvalRunPage(BaseModel):
    items: list[EvalRunOut]


# -- helpers ----------------------------------------------------------------


_SUITE_SELECT = (
    "SELECT s.id, s.name, s.description, s.judge_profile_name, s.kind,"
    " COUNT(c.id) AS case_count"
    " FROM eval_suites s LEFT JOIN eval_cases c ON c.suite_id = s.id"
)

_CASE_COLUMNS = "id, suite_id, name, input, assertions, weight, source, source_run_id"


def _as_json(value: Any, default: Any) -> Any:
    if isinstance(value, str):
        return json.loads(value)
    return value if value is not None else default


def _suite_out(row: Any) -> EvalSuiteOut:
    return EvalSuiteOut(
        id=str(row.id),
        name=str(row.name),
        description=str(row.description or ""),
        judge_profile_name=str(row.judge_profile_name) if row.judge_profile_name else None,
        case_count=int(row.case_count),
        kind=str(row.kind),
    )


def _case_out(row: Any) -> EvalCaseOut:
    return EvalCaseOut(
        id=str(row.id),
        suite_id=str(row.suite_id),
        name=str(row.name or ""),
        input=_as_json(row.input, {}),
        assertions=_as_json(row.assertions, []),
        weight=float(row.weight),
        source=str(row.source),
        source_run_id=str(row.source_run_id) if row.source_run_id else None,
    )


async def _require_profile(conn: AsyncConnection, name: str) -> None:
    exists = (
        await conn.execute(text("SELECT 1 FROM model_profiles WHERE name = :name"), {"name": name})
    ).first()
    if exists is None:
        raise ApiError(422, "unknown_profile", f"no such model profile: {name}")


async def _fetch_suite(conn: AsyncConnection, suite_id: str) -> EvalSuiteOut:
    row = (
        await conn.execute(
            text(f"{_SUITE_SELECT} WHERE s.id = :id GROUP BY s.id"), {"id": suite_id}
        )
    ).first()
    if row is None:
        raise ApiError(404, "not_found", f"eval suite {suite_id} not found")
    return _suite_out(row)


async def _require_suite(conn: AsyncConnection, suite_id: str) -> None:
    row = (
        await conn.execute(text("SELECT 1 FROM eval_suites WHERE id = :id"), {"id": suite_id})
    ).first()
    if row is None:
        raise ApiError(404, "not_found", f"eval suite {suite_id} not found")


def _normalize_assertions(raw: Any) -> str:
    """Validate against the WS4 catalog and return the normalized jsonb text.

    Raises `ApiError(422, "invalid_assertions", ...)` on any catalog rejection
    (unknown type, bad params), surfacing the first pydantic error message.
    """
    try:
        parsed = parse_assertions(raw)
    except ValidationError as exc:
        raise ApiError(422, "invalid_assertions", str(exc.errors()[0].get("msg", exc))) from exc
    normalized = [_compact(a.model_dump(by_alias=True, exclude_none=True)) for a in parsed]
    return json.dumps(normalized)


#: Step Workbench 2.3 targeting fields at their defaults. Stored only when an
#: assertion names a `step`, so every case written before stays byte-identical.
_TARGET_DEFAULTS = {"port": "main", "items": "first", "source": "output"}


def _compact(assertion: dict[str, Any]) -> dict[str, Any]:
    return {
        key: value
        for key, value in assertion.items()
        if key not in _TARGET_DEFAULTS or _TARGET_DEFAULTS[key] != value
    }


def _case_input_from_doc(doc: Any) -> dict[str, Any]:
    """A run's stored trigger input as an eval case input. Trigger inputs are
    an items envelope `{"main": [{"json": {...}}]}`; unwrap it when present,
    else use the doc itself if it is a dict."""
    if isinstance(doc, dict):
        main = doc.get("main")
        if isinstance(main, list) and main and isinstance(main[0], dict):
            payload = main[0].get("json")
            if isinstance(payload, dict):
                return payload
        return doc
    return {}


def _longest_text(doc: Any) -> str:
    """The rendered answer of an output document: its longest string leaf
    (mirrors `_document_texts` in the guardrails activity)."""
    leaves: list[str] = []

    def _walk(value: Any) -> None:
        if isinstance(value, str):
            if value:
                leaves.append(value)
        elif isinstance(value, dict):
            for child in value.values():
                _walk(child)
        elif isinstance(value, list):
            for child in value:
                _walk(child)

    _walk(doc)
    return max(leaves, key=len) if leaves else ""


# -- suites -----------------------------------------------------------------


@evals_router.get("")
async def list_suites(ctx: WorkspaceDep, deps: DepsDep) -> EvalSuitePage:
    async with _tx(deps, ctx.workspace_id) as conn:
        rows = (await conn.execute(text(f"{_SUITE_SELECT} GROUP BY s.id ORDER BY s.name"))).all()
    return EvalSuitePage(items=[_suite_out(row) for row in rows])


@evals_router.post("", status_code=201)
async def create_suite(body: EvalSuiteCreate, ctx: WorkspaceDep, deps: DepsDep) -> EvalSuiteOut:
    suite_id = str(uuid7())
    async with _tx(deps, ctx.workspace_id) as conn:
        if body.judge_profile_name is not None:
            await _require_profile(conn, body.judge_profile_name)
        try:
            await conn.execute(
                text(
                    "INSERT INTO eval_suites"
                    " (id, workspace_id, name, description, judge_profile_name)"
                    " VALUES (:id, :ws, :name, :description, :judge_profile_name)"
                ),
                {
                    "id": suite_id,
                    "ws": ctx.workspace_id,
                    "name": body.name,
                    "description": body.description,
                    "judge_profile_name": body.judge_profile_name,
                },
            )
        except IntegrityError as exc:
            raise ApiError(
                409, "duplicate_name", f"an eval suite named {body.name!r} already exists"
            ) from exc
        return await _fetch_suite(conn, suite_id)


# Declared before the parameterized /{suite_id} routes so "judge-profile"
# never matches the path parameter.
@evals_router.get("/judge-profile")
async def get_judge_profile(ctx: WorkspaceDep, deps: DepsDep) -> JudgeProfileOut:
    async with _tx(deps, ctx.workspace_id) as conn:
        row = (
            await conn.execute(
                text(
                    "SELECT settings->>:key AS profile_name FROM workspaces"
                    " WHERE id = NULLIF(current_setting('app.workspace_id', true), '')::uuid"
                ),
                {"key": _JUDGE_SETTING},
            )
        ).first()
    return JudgeProfileOut(profile_name=row.profile_name if row is not None else None)


@evals_router.put("/judge-profile")
async def put_judge_profile(
    body: JudgeProfileOut, ctx: WorkspaceDep, deps: DepsDep
) -> JudgeProfileOut:
    """Set (or clear, with null) the workspace's eval judge model profile."""
    async with _tx(deps, ctx.workspace_id) as conn:
        if body.profile_name:
            await _require_profile(conn, body.profile_name)
            await conn.execute(
                text(
                    "UPDATE workspaces SET settings = jsonb_set(settings, :path,"
                    " to_jsonb(CAST(:value AS text)), true), updated_at = now()"
                    " WHERE id = NULLIF(current_setting('app.workspace_id', true), '')::uuid"
                ),
                {"path": [_JUDGE_SETTING], "value": body.profile_name},
            )
        else:
            await conn.execute(
                text(
                    "UPDATE workspaces SET settings = settings - :key, updated_at = now()"
                    " WHERE id = NULLIF(current_setting('app.workspace_id', true), '')::uuid"
                ),
                {"key": _JUDGE_SETTING},
            )
    return JudgeProfileOut(profile_name=body.profile_name or None)


# Declared before /{suite_id} for the same path-precedence reason as
# judge-profile. The P7.6 online-eval sampler reads these from the workspace
# settings: what fraction of prod runs to judge, and how far the 7-day score
# may drift below the promotion-gate score before a drift alert fires.
@evals_router.get("/online-config")
async def get_online_config(ctx: WorkspaceDep, deps: DepsDep) -> OnlineEvalConfig:
    defaults = OnlineEvalConfig()
    async with _tx(deps, ctx.workspace_id) as conn:
        row = (
            await conn.execute(
                text(
                    "SELECT settings->>:pct_key AS sample_pct,"
                    " settings->>:delta_key AS drift_delta FROM workspaces"
                    " WHERE id = NULLIF(current_setting('app.workspace_id', true), '')::uuid"
                ),
                {"pct_key": ONLINE_SAMPLE_PCT_SETTING, "delta_key": ONLINE_DRIFT_DELTA_SETTING},
            )
        ).first()
    if row is None:
        return defaults
    return OnlineEvalConfig(
        sample_pct=float(row.sample_pct) if row.sample_pct is not None else defaults.sample_pct,
        drift_delta=float(row.drift_delta) if row.drift_delta is not None else defaults.drift_delta,
    )


@evals_router.put("/online-config")
async def put_online_config(
    body: OnlineEvalConfig, ctx: WorkspaceDep, deps: DepsDep
) -> OnlineEvalConfig:
    """Persist the online-eval sampling percentage and drift delta. Numeric
    values go through `to_jsonb(CAST(... AS double precision))` — asyncpg would
    otherwise bind the bare number as text and store a JSON string."""
    async with _tx(deps, ctx.workspace_id) as conn:
        for setting, value in (
            (ONLINE_SAMPLE_PCT_SETTING, body.sample_pct),
            (ONLINE_DRIFT_DELTA_SETTING, body.drift_delta),
        ):
            await conn.execute(
                text(
                    "UPDATE workspaces SET settings = jsonb_set(settings, :path,"
                    " to_jsonb(CAST(:value AS double precision)), true), updated_at = now()"
                    " WHERE id = NULLIF(current_setting('app.workspace_id', true), '')::uuid"
                ),
                {"path": [setting], "value": value},
            )
    return body


@evals_router.get("/{suite_id}")
async def get_suite(suite_id: str, ctx: WorkspaceDep, deps: DepsDep) -> EvalSuiteOut:
    async with _tx(deps, ctx.workspace_id) as conn:
        return await _fetch_suite(conn, suite_id)


@evals_router.patch("/{suite_id}")
async def update_suite(
    suite_id: str, body: EvalSuiteUpdate, ctx: WorkspaceDep, deps: DepsDep
) -> EvalSuiteOut:
    fields = body.model_fields_set
    async with _tx(deps, ctx.workspace_id) as conn:
        await _require_suite(conn, suite_id)
        sets: list[str] = []
        params: dict[str, Any] = {"id": suite_id}
        if "name" in fields:
            if body.name is None:
                raise ApiError(422, "invalid_field", "name cannot be null")
            sets.append("name = :name")
            params["name"] = body.name
        if "description" in fields:
            if body.description is None:
                raise ApiError(422, "invalid_field", "description cannot be null")
            sets.append("description = :description")
            params["description"] = body.description
        if "judge_profile_name" in fields:
            if body.judge_profile_name is not None:
                await _require_profile(conn, body.judge_profile_name)
            sets.append("judge_profile_name = :judge_profile_name")
            params["judge_profile_name"] = body.judge_profile_name
        sets.append("updated_at = now()")
        try:
            await conn.execute(
                text(f"UPDATE eval_suites SET {', '.join(sets)} WHERE id = :id"), params
            )
        except IntegrityError as exc:
            raise ApiError(
                409, "duplicate_name", f"an eval suite named {body.name!r} already exists"
            ) from exc
        return await _fetch_suite(conn, suite_id)


@evals_router.delete("/{suite_id}", status_code=204, response_class=Response)
async def delete_suite(suite_id: str, ctx: WorkspaceDep, deps: DepsDep) -> Response:
    async with _tx(deps, ctx.workspace_id) as conn:
        result = await conn.execute(
            text("DELETE FROM eval_suites WHERE id = :id"), {"id": suite_id}
        )
        if result.rowcount == 0:
            raise ApiError(404, "not_found", f"eval suite {suite_id} not found")
    return Response(status_code=204)


# -- cases ------------------------------------------------------------------


@evals_router.get("/{suite_id}/cases")
async def list_cases(suite_id: str, ctx: WorkspaceDep, deps: DepsDep) -> EvalCasePage:
    async with _tx(deps, ctx.workspace_id) as conn:
        await _require_suite(conn, suite_id)
        rows = (
            await conn.execute(
                text(
                    f"SELECT {_CASE_COLUMNS} FROM eval_cases"
                    " WHERE suite_id = :suite_id ORDER BY created_at"
                ),
                {"suite_id": suite_id},
            )
        ).all()
    return EvalCasePage(items=[_case_out(row) for row in rows])


@evals_router.post("/{suite_id}/cases", status_code=201)
async def create_case(
    suite_id: str, body: EvalCaseCreate, ctx: WorkspaceDep, deps: DepsDep
) -> EvalCaseOut:
    assertions_json = _normalize_assertions(body.assertions)
    case_id = str(uuid7())
    async with _tx(deps, ctx.workspace_id) as conn:
        await _require_suite(conn, suite_id)
        row = (
            await conn.execute(
                text(
                    "INSERT INTO eval_cases"
                    " (id, workspace_id, suite_id, name, input, assertions, weight, source)"
                    " VALUES (:id, :ws, :suite_id, :name, CAST(:input AS jsonb),"
                    " CAST(:assertions AS jsonb), :weight, 'manual')"
                    f" RETURNING {_CASE_COLUMNS}"
                ),
                {
                    "id": case_id,
                    "ws": ctx.workspace_id,
                    "suite_id": suite_id,
                    "name": body.name,
                    "input": json.dumps(body.input),
                    "assertions": assertions_json,
                    "weight": body.weight,
                },
            )
        ).first()
    assert row is not None
    return _case_out(row)


@evals_router.patch("/{suite_id}/cases/{case_id}")
async def update_case(
    suite_id: str, case_id: str, body: EvalCaseUpdate, ctx: WorkspaceDep, deps: DepsDep
) -> EvalCaseOut:
    fields = body.model_fields_set
    sets: list[str] = []
    params: dict[str, Any] = {"id": case_id, "suite_id": suite_id}
    if "name" in fields:
        sets.append("name = :name")
        params["name"] = body.name
    if "input" in fields:
        sets.append("input = CAST(:input AS jsonb)")
        params["input"] = json.dumps(body.input)
    if "assertions" in fields:
        sets.append("assertions = CAST(:assertions AS jsonb)")
        params["assertions"] = _normalize_assertions(body.assertions)
    if "weight" in fields:
        sets.append("weight = :weight")
        params["weight"] = body.weight
    sets.append("updated_at = now()")
    async with _tx(deps, ctx.workspace_id) as conn:
        row = (
            await conn.execute(
                text(
                    f"UPDATE eval_cases SET {', '.join(sets)}"
                    " WHERE id = :id AND suite_id = :suite_id"
                    f" RETURNING {_CASE_COLUMNS}"
                ),
                params,
            )
        ).first()
        if row is None:
            raise ApiError(404, "not_found", f"eval case {case_id} not found")
    return _case_out(row)


@evals_router.delete("/{suite_id}/cases/{case_id}", status_code=204, response_class=Response)
async def delete_case(suite_id: str, case_id: str, ctx: WorkspaceDep, deps: DepsDep) -> Response:
    async with _tx(deps, ctx.workspace_id) as conn:
        result = await conn.execute(
            text("DELETE FROM eval_cases WHERE id = :id AND suite_id = :suite_id"),
            {"id": case_id, "suite_id": suite_id},
        )
        if result.rowcount == 0:
            raise ApiError(404, "not_found", f"eval case {case_id} not found")
    return Response(status_code=204)


@evals_router.post("/{suite_id}/cases/from-run/{run_id}", status_code=201)
async def seed_case_from_run(
    suite_id: str, run_id: str, body: SeedFromRun, ctx: WorkspaceDep, deps: DepsDep
) -> EvalCaseOut:
    """Seed a case from a real run: its input payload becomes the case input,
    and its rendered answer seeds a default `judge` assertion (unless explicit
    assertions are supplied). With `node_id` (P7.7 trace-to-fix), the
    reference answer comes from that step's recorded output instead — the
    case input stays the run's trigger input, since steps don't record their
    own inputs."""
    case_id = str(uuid7())
    async with _tx(deps, ctx.workspace_id) as conn:
        await _require_suite(conn, suite_id)
        run = (
            await conn.execute(
                text("SELECT input_ref, output_ref FROM runs WHERE id = :run_id"),
                {"run_id": run_id},
            )
        ).first()
        if run is None:
            raise ApiError(404, "not_found", f"run {run_id} not found")

        case_input: dict[str, Any] = {}
        input_read = False
        if run.input_ref and deps.object_store is not None:
            doc = await deps.object_store.get_json(run.input_ref)
            if doc is not None:
                input_read = True
                case_input = _case_input_from_doc(doc)

        if body.node_id is not None:
            step = (
                await conn.execute(
                    text(
                        "SELECT output_ref FROM run_steps"
                        " WHERE run_id = :run_id AND node_id = :node_id"
                    ),
                    {"run_id": run_id, "node_id": body.node_id},
                )
            ).first()
            if step is None:
                raise ApiError(404, "step_not_found", f"run {run_id} has no step {body.node_id!r}")
            output_ref = step.output_ref
        else:
            output_ref = run.output_ref
            if output_ref is None:
                step = (
                    await conn.execute(
                        text(
                            "SELECT output_ref FROM run_steps"
                            " WHERE run_id = :run_id AND output_ref IS NOT NULL"
                            " ORDER BY step_index DESC LIMIT 1"
                        ),
                        {"run_id": run_id},
                    )
                ).first()
                output_ref = step.output_ref if step is not None else None

        reference_text = ""
        output_read = False
        if output_ref and deps.object_store is not None:
            out_doc = await deps.object_store.get_json(output_ref)
            if out_doc is not None:
                output_read = True
                reference_text = _longest_text(out_doc)

        if not input_read and not output_read:
            raise ApiError(
                422, "run_has_no_payloads", f"run {run_id} has no input or output payload to seed"
            )

        default_name = f"run {run_id[:8]}"
        if body.node_id:
            default_name += f" · {body.node_id}"

        if body.assertions is not None:
            assertions_json = _normalize_assertions(body.assertions)
        else:
            if reference_text:
                rubric = (
                    "The response fulfils the user's request at least as well as the"
                    " reference response.\n\nREFERENCE RESPONSE:\n" + reference_text
                )
            else:
                rubric = "The response fulfils the user's request."
            assertions_json = _normalize_assertions(
                [{"type": "judge", "rubric": rubric, "threshold": 3.5}]
            )

        row = (
            await conn.execute(
                text(
                    "INSERT INTO eval_cases"
                    " (id, workspace_id, suite_id, name, input, assertions, weight, source,"
                    "  source_run_id)"
                    " VALUES (:id, :ws, :suite_id, :name, CAST(:input AS jsonb),"
                    " CAST(:assertions AS jsonb), 1, 'run', :source_run_id)"
                    f" RETURNING {_CASE_COLUMNS}"
                ),
                {
                    "id": case_id,
                    "ws": ctx.workspace_id,
                    "suite_id": suite_id,
                    "name": body.name or default_name,
                    "input": json.dumps(case_input),
                    "assertions": assertions_json,
                    "source_run_id": run_id,
                },
            )
        ).first()
    assert row is not None
    return _case_out(row)


# -- eval runs (P7.4) ---------------------------------------------------------


_EVAL_RUN_COLUMNS = (
    "id, suite_id, flow_id, flow_version, status, score, error, created_at, completed_at"
)


def _eval_run_out(row: Any) -> EvalRunOut:
    return EvalRunOut(
        id=str(row.id),
        suite_id=str(row.suite_id),
        flow_id=str(row.flow_id),
        flow_version=int(row.flow_version),
        status=str(row.status),
        score=float(row.score) if row.score is not None else None,
        error=str(row.error) if row.error else None,
        created_at=row.created_at,
        completed_at=row.completed_at,
    )


@evals_router.post("/{suite_id}/run", status_code=202)
async def trigger_eval_run(
    suite_id: str, body: EvalRunCreate, ctx: WorkspaceDep, deps: DepsDep
) -> EvalRunOut:
    """Run the suite against a flow's published version: every case fans out
    as a child run in simulate mode through the tamtree-system
    `EvalRunWorkflow`. Returns 202 with the queued eval run."""
    if deps.temporal_system is None:
        raise ApiError(500, "internal", "temporal is unavailable")
    eval_run_id = str(uuid7())
    async with _tx(deps, ctx.workspace_id) as conn:
        await _require_suite(conn, suite_id)
        cases = (
            await conn.execute(
                text("SELECT COUNT(*) AS n FROM eval_cases WHERE suite_id = :id"),
                {"id": suite_id},
            )
        ).scalar_one()
        if not int(cases):
            raise ApiError(422, "suite_has_no_cases", "add at least one case before running")
        flow = (
            await conn.execute(
                text(
                    "SELECT f.id, v.version FROM flows f"
                    " LEFT JOIN flow_versions v ON v.id = f.active_version_id"
                    " WHERE f.id = :id"
                ),
                {"id": body.flow_id},
            )
        ).first()
        if flow is None:
            raise ApiError(404, "not_found", f"flow {body.flow_id} not found")
        if flow.version is None:
            raise ApiError(409, "conflict", f"flow {body.flow_id} has no published version")
        await check_budget(conn, ctx.workspace_id)  # P4.9: eval runs spend real tokens
        row = (
            await conn.execute(
                text(
                    "INSERT INTO eval_runs (id, workspace_id, suite_id, flow_id, flow_version)"
                    " VALUES (:id, :ws, :suite_id, :flow_id, :version)"
                    f" RETURNING {_EVAL_RUN_COLUMNS}"
                ),
                {
                    "id": eval_run_id,
                    "ws": ctx.workspace_id,
                    "suite_id": suite_id,
                    "flow_id": body.flow_id,
                    "version": int(flow.version),
                },
            )
        ).first()
    assert row is not None
    from tamtree_engine import TQ_DEFAULT, EvalRunInput
    from tamtree_engine.workflows import EvalRunWorkflow

    await deps.temporal_system.start_workflow(
        EvalRunWorkflow.run,
        EvalRunInput(workspace_id=ctx.workspace_id, eval_run_id=eval_run_id),
        id=f"eval-run-{eval_run_id}",
        task_queue=TQ_DEFAULT,
    )
    return _eval_run_out(row)


@evals_router.get("/{suite_id}/runs")
async def list_eval_runs(suite_id: str, ctx: WorkspaceDep, deps: DepsDep) -> EvalRunPage:
    async with _tx(deps, ctx.workspace_id) as conn:
        await _require_suite(conn, suite_id)
        rows = (
            await conn.execute(
                text(
                    f"SELECT {_EVAL_RUN_COLUMNS} FROM eval_runs"
                    " WHERE suite_id = :id ORDER BY id DESC"
                ),
                {"id": suite_id},
            )
        ).all()
    return EvalRunPage(items=[_eval_run_out(row) for row in rows])


@evals_router.get("/{suite_id}/runs/{eval_run_id}")
async def get_eval_run(
    suite_id: str, eval_run_id: str, ctx: WorkspaceDep, deps: DepsDep
) -> EvalRunDetail:
    async with _tx(deps, ctx.workspace_id) as conn:
        row = (
            await conn.execute(
                text(
                    f"SELECT {_EVAL_RUN_COLUMNS}, results FROM eval_runs"
                    " WHERE id = :id AND suite_id = :suite_id"
                ),
                {"id": eval_run_id, "suite_id": suite_id},
            )
        ).first()
    if row is None:
        raise ApiError(404, "not_found", f"eval run {eval_run_id} not found")
    base = _eval_run_out(row)
    results = row.results
    if isinstance(results, str):
        results = json.loads(results)
    return EvalRunDetail(**base.model_dump(), results=results if isinstance(results, list) else [])
