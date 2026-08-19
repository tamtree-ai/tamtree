"""P4.1 models surface (§5, WS3): `/api/models` — model-profile CRUD, the
test-connection probe, and the global `model_pricing` price book, all behind
session auth (pattern: `studio.py`).

Layering (§20.2 rule 3): this module imports **only** `tamtree_ai.models`
(the litellm-only Router layer) — never `tamtree_ai.providers`, whose
langchain adapter must stay inside `packages/ai`.

API keys never come back out: a profile's key is written to a `credentials`
row via the §7 envelope crypto (`crypto.py`) and surfaces only as the
`has_credential` bool. The pricing routes are declared before the
`/{profile_id}` routes so "pricing" never parses as a profile id.
"""

import json
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection
from tamtree_ai.models import FAKE_PROVIDER, TestConnectionResult
from tamtree_sdk.ids import uuid7

from tamtree_server.auth import WorkspaceDep, require_workspace
from tamtree_server.crypto import EnvelopeCrypto, credential_aad
from tamtree_server.v1 import ApiError, DepsDep, V1Deps

__all__ = ["models_router"]

models_router = APIRouter(prefix="/api/models", dependencies=[Depends(require_workspace)])

#: What a profile is for (P5.1, migration 0076's CHECK). Not a provider list and
#: not a capability claim — LiteLLM decides what a model can actually do at call
#: time; this is what the *pickers* filter on and what shape the probe uses.
MODALITIES = ("chat", "embedding", "rerank")
_MODALITY_PATTERN = f"^({'|'.join(MODALITIES)})$"

#: The two `params` keys `_litellm_params` reads as the endpoint (CHG-G3).
_BASE_URL_PARAMS = ("base_url", "api_base")


@asynccontextmanager
async def _tx(deps: V1Deps, workspace_id: str) -> AsyncIterator[AsyncConnection]:
    """One transaction carrying the session workspace's RLS context."""
    async with deps.db.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
            {"workspace_id": workspace_id},
        )
        yield conn


def _check_uuid(value: str, what: str) -> None:
    try:
        uuid.UUID(value)
    except ValueError as error:
        raise ApiError(422, "validation_error", f"invalid {what}") from error


def _crypto(deps: V1Deps) -> EnvelopeCrypto:
    if deps.crypto is None:
        raise ApiError(500, "internal", "credential crypto is unavailable")
    return deps.crypto


# -- schemas ----------------------------------------------------------------


class ModelProfileCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    provider: str = Field(min_length=1, max_length=100)
    model: str = Field(min_length=1, max_length=200)
    params: dict[str, Any] = Field(default_factory=dict)
    api_key: str | None = None
    aws_credential: dict[str, str] | None = None
    is_default: bool = False
    modality: str = Field(default="chat", pattern=_MODALITY_PATTERN)


class ModelProfileUpdate(BaseModel):
    """Partial update. Each credential field is tri-state: absent/None = keep
    the stored credential, an empty value (``""`` for `api_key`, ``{}`` for
    `aws_credential`) = remove it, anything else = replace it. A request may
    carry at most one of `api_key` / `aws_credential` (a profile holds one
    credential row)."""

    name: str | None = Field(default=None, min_length=1, max_length=200)
    provider: str | None = Field(default=None, min_length=1, max_length=100)
    model: str | None = Field(default=None, min_length=1, max_length=200)
    params: dict[str, Any] | None = None
    api_key: str | None = None
    aws_credential: dict[str, str] | None = None
    is_default: bool | None = None
    modality: str | None = Field(default=None, pattern=_MODALITY_PATTERN)


class ModelProfileOut(BaseModel):
    """A profile as the models page sees it: the key is redacted to a bool."""

    id: str
    name: str
    provider: str
    model: str
    params: dict[str, Any]
    is_default: bool
    has_credential: bool
    #: P5.1: what the profile is for — `chat` | `embedding` | `rerank`.
    modality: str
    created_at: datetime
    updated_at: datetime


class ModelProfilePage(BaseModel):
    items: list[ModelProfileOut]


class ModelPricingOut(BaseModel):
    id: str
    provider: str
    model: str
    input_per_1k: Decimal
    output_per_1k: Decimal
    updated_at: datetime


class ModelPricingPage(BaseModel):
    items: list[ModelPricingOut]


class ModelPricingUpdate(BaseModel):
    input_per_1k: Decimal = Field(ge=0, le=Decimal("999999.999999"))
    output_per_1k: Decimal = Field(ge=0, le=Decimal("999999.999999"))


_PROFILE_SELECT = (
    "SELECT p.id, p.name, p.provider, p.model, p.params, p.is_default, p.modality,"
    " p.credential_id IS NOT NULL AS has_credential, p.created_at, p.updated_at,"
    " p.credential_id"
    " FROM model_profiles p"
)


def _profile_out(row: Any) -> ModelProfileOut:
    return ModelProfileOut(
        id=str(row.id),
        name=row.name,
        provider=row.provider,
        model=row.model,
        params=row.params or {},
        is_default=row.is_default,
        has_credential=row.has_credential,
        modality=str(row.modality or "chat"),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


async def _fetch_profile(conn: AsyncConnection, workspace_id: str, profile_id: str) -> Any:
    _check_uuid(profile_id, "profile id")
    row = (
        await conn.execute(
            text(f"{_PROFILE_SELECT} WHERE p.id = :id AND p.workspace_id = :ws"),
            {"id": profile_id, "ws": workspace_id},
        )
    ).first()
    if row is None:
        raise ApiError(404, "not_found", f"model profile {profile_id} not found")
    return row


async def _check_name_free(
    conn: AsyncConnection, workspace_id: str, name: str, *, exclude_id: str | None = None
) -> None:
    """Profiles route by name (§5.1) — duplicates would be ambiguous."""
    row = (
        await conn.execute(
            text(
                "SELECT id FROM model_profiles WHERE workspace_id = :ws AND name = :name"
                " AND (CAST(:exclude AS uuid) IS NULL OR id != CAST(:exclude AS uuid))"
            ),
            {"ws": workspace_id, "name": name, "exclude": exclude_id},
        )
    ).first()
    if row is not None:
        raise ApiError(409, "conflict", f"a model profile named {name!r} already exists")


# -- credential payload validation -------------------------------------------

# The `aws_sigv4` payload (CHG-B2). The two reserved fields are stored but never
# acted on in v1 — they exist so a future cross-account AssumeRole resolver is an
# additive branch, not a schema migration.
_AWS_SIGV4_REQUIRED = ("aws_access_key_id", "aws_secret_access_key")
_AWS_SIGV4_KEYS = (
    *_AWS_SIGV4_REQUIRED,
    "aws_session_token",
    "aws_region_name",
    "aws_role_arn",
    "aws_external_id",
)


def _validate_aws_credential(cred: dict[str, str]) -> str:
    """Validate an `aws_credential` payload and return the JSON to encrypt.
    Only the schema keys are allowed; the two required keys must be non-empty.
    Empty values are dropped so the stored blob carries only what was set."""
    unknown = sorted(set(cred) - set(_AWS_SIGV4_KEYS))
    if unknown:
        raise ApiError(422, "validation_error", f"unknown AWS credential field(s): {unknown}")
    for key in _AWS_SIGV4_REQUIRED:
        if not cred.get(key):
            raise ApiError(422, "validation_error", f"{key} is required for an AWS credential")
    return json.dumps({key: cred[key] for key in _AWS_SIGV4_KEYS if cred.get(key)})


def _validate_base_url(params: dict[str, Any] | None) -> None:
    """CHG-G3: a server address must be an absolute http(s) URL.

    `params` is plaintext JSONB accepted as-is, and since P5.1 the field is
    offered for *every* non-Bedrock provider — so a typo that used to be
    impossible to make now fails at call time with a provider error that names
    the model rather than the address. Checked here, where the message can name
    the field.

    Scheme and host only: no reachability probe, because that is exactly what
    Test connection is for, and a create request that blocks on a network round
    trip is a create request that times out when the address is wrong.
    """
    if not params:
        return
    for key in _BASE_URL_PARAMS:
        value = params.get(key)
        if value is None or value == "":
            continue
        parsed = urlparse(str(value))
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ApiError(
                422,
                "validation_error",
                f"{key} must be a full address starting with http:// or https://",
            )


def _reject_aws_params(params: dict[str, Any] | None) -> None:
    """Close the plaintext-JSONB footgun: AWS secrets must go through the
    encrypted credential, never `model_profiles.params`. Only the non-secret
    `aws_region_name` routing param is allowed there."""
    if not params:
        return
    for key in params:
        if key.startswith("aws_") and key != "aws_region_name":
            raise ApiError(
                422, "validation_error", "AWS secrets belong in the credential, not params"
            )


async def _store_model_credential(
    conn: AsyncConnection,
    crypto: EnvelopeCrypto,
    workspace_id: str,
    profile_name: str,
    plaintext: str,
    cred_type: str,
    existing_credential_id: str | None,
) -> str:
    """Write an opaque credential string into `credentials` (§7) under the
    given `type` and return the row id. For `api_key` the plaintext is the
    bearer key; for `aws_sigv4` it is `json.dumps` of the validated payload."""
    # SEC-B1: the encryption binds to the row id, so it must be known before the
    # seal (both the update and insert paths share one `credentials`-table AAD).
    credential_id = existing_credential_id or str(uuid7())
    data_enc = await crypto.encrypt(
        conn, workspace_id, plaintext, aad=credential_aad(workspace_id, credential_id)
    )
    if existing_credential_id is not None:
        await conn.execute(
            text(
                "UPDATE credentials SET data_enc = :data, name = :name, type = :type,"
                " updated_at = now() WHERE id = :id AND workspace_id = :ws"
            ),
            {
                "data": data_enc,
                "name": profile_name,
                "type": cred_type,
                "id": existing_credential_id,
                "ws": workspace_id,
            },
        )
        return existing_credential_id
    await conn.execute(
        text(
            "INSERT INTO credentials (id, workspace_id, name, type, data_enc)"
            " VALUES (:id, :ws, :name, :type, :data)"
        ),
        {
            "id": credential_id,
            "ws": workspace_id,
            "name": profile_name,
            "type": cred_type,
            "data": data_enc,
        },
    )
    return credential_id


async def _drop_credential(
    conn: AsyncConnection, workspace_id: str, credential_id: str | None
) -> None:
    if credential_id is not None:
        await conn.execute(
            text("DELETE FROM credentials WHERE id = :id AND workspace_id = :ws"),
            {"id": credential_id, "ws": workspace_id},
        )


def _guard_chat_only_default(is_default: bool, modality: str) -> None:
    """Only a chat model may be the workspace default.

    The default is what every caller falls back to when it names no profile, and
    it carries no modality of its own — so an embedding profile sitting there
    means an embedding model answering chat calls, and (before the Embedding
    collection existed) a chat model answering embedding ones. Callers that want
    a non-chat model reach for a collection now; this keeps the one shared
    fallback in the one shape it can safely be."""
    if is_default and modality != "chat":
        raise ApiError(
            422,
            "validation_error",
            "Only a chat model can be the workspace default."
            " Put embedding and rerank models in a model collection instead.",
        )


async def _clear_default(conn: AsyncConnection, workspace_id: str) -> None:
    await conn.execute(
        text(
            "UPDATE model_profiles SET is_default = false WHERE workspace_id = :ws AND is_default"
        ),
        {"ws": workspace_id},
    )


# -- pricing (global price book; declared before /{profile_id}) ---------------


@models_router.get("/pricing")
async def list_pricing(ctx: WorkspaceDep, deps: DepsDep) -> ModelPricingPage:
    async with _tx(deps, ctx.workspace_id) as conn:
        rows = (
            await conn.execute(
                text(
                    "SELECT id, provider, model, input_per_1k, output_per_1k, updated_at"
                    " FROM model_pricing ORDER BY provider, model"
                )
            )
        ).all()
    return ModelPricingPage(
        items=[ModelPricingOut(**{**dict(row._mapping), "id": str(row.id)}) for row in rows]
    )


@models_router.put("/pricing/{pricing_id}")
async def update_pricing(
    pricing_id: str, body: ModelPricingUpdate, ctx: WorkspaceDep, deps: DepsDep
) -> ModelPricingOut:
    """Operator edit of one price-book row — edits stick (the 0005 seed
    never resets them)."""
    _check_uuid(pricing_id, "pricing id")
    async with _tx(deps, ctx.workspace_id) as conn:
        row = (
            await conn.execute(
                text(
                    "UPDATE model_pricing SET input_per_1k = :input, output_per_1k = :output,"
                    " updated_at = now() WHERE id = :id"
                    " RETURNING id, provider, model, input_per_1k, output_per_1k, updated_at"
                ),
                {"input": body.input_per_1k, "output": body.output_per_1k, "id": pricing_id},
            )
        ).first()
    if row is None:
        raise ApiError(404, "not_found", f"pricing row {pricing_id} not found")
    return ModelPricingOut(**{**dict(row._mapping), "id": str(row.id)})


# -- model profiles -----------------------------------------------------------


@models_router.get("")
async def list_profiles(
    ctx: WorkspaceDep, deps: DepsDep, modality: str | None = None
) -> ModelProfilePage:
    """Every profile, or only those of one modality (P5.1).

    Filtered server-side rather than in each caller because the KB embedding
    picker's whole job is to offer nothing that cannot embed — a client-side
    filter would still ship the chat profiles to a page that must not show them,
    and every new picker would reimplement the same predicate.
    """
    if modality is not None and modality not in MODALITIES:
        raise ApiError(422, "validation_error", f"modality must be one of {', '.join(MODALITIES)}")
    where = "p.workspace_id = :ws" + (" AND p.modality = :modality" if modality else "")
    params: dict[str, Any] = {"ws": ctx.workspace_id}
    if modality:
        params["modality"] = modality
    async with _tx(deps, ctx.workspace_id) as conn:
        rows = (
            await conn.execute(text(f"{_PROFILE_SELECT} WHERE {where} ORDER BY p.name"), params)
        ).all()
    return ModelProfilePage(items=[_profile_out(row) for row in rows])


@models_router.post("", status_code=201)
async def create_profile(
    body: ModelProfileCreate, ctx: WorkspaceDep, deps: DepsDep
) -> ModelProfileOut:
    if body.api_key and body.aws_credential:
        raise ApiError(
            422, "validation_error", "provide either api_key or aws_credential, not both"
        )
    _reject_aws_params(body.params)
    _validate_base_url(body.params)
    _guard_chat_only_default(body.is_default, body.modality)
    profile_id = str(uuid7())
    async with _tx(deps, ctx.workspace_id) as conn:
        await _check_name_free(conn, ctx.workspace_id, body.name)
        credential_id = None
        if body.api_key:
            credential_id = await _store_model_credential(
                conn, _crypto(deps), ctx.workspace_id, body.name, body.api_key, "api_key", None
            )
        elif body.aws_credential:
            plaintext = _validate_aws_credential(body.aws_credential)
            credential_id = await _store_model_credential(
                conn, _crypto(deps), ctx.workspace_id, body.name, plaintext, "aws_sigv4", None
            )
        if body.is_default:
            await _clear_default(conn, ctx.workspace_id)
        await conn.execute(
            text(
                "INSERT INTO model_profiles"
                " (id, workspace_id, name, provider, model, params, credential_id,"
                "  is_default, modality)"
                " VALUES (:id, :ws, :name, :provider, :model, CAST(:params AS jsonb),"
                " :credential_id, :is_default, :modality)"
            ),
            {
                "id": profile_id,
                "ws": ctx.workspace_id,
                "name": body.name,
                "provider": body.provider,
                "model": body.model,
                "params": json.dumps(body.params),
                "credential_id": credential_id,
                "is_default": body.is_default,
                "modality": body.modality,
            },
        )
        row = await _fetch_profile(conn, ctx.workspace_id, profile_id)
    return _profile_out(row)


@models_router.put("/{profile_id}")
async def update_profile(
    profile_id: str, body: ModelProfileUpdate, ctx: WorkspaceDep, deps: DepsDep
) -> ModelProfileOut:
    if body.api_key is not None and body.aws_credential is not None:
        raise ApiError(
            422, "validation_error", "provide either api_key or aws_credential, not both"
        )
    _reject_aws_params(body.params)
    _validate_base_url(body.params)
    async with _tx(deps, ctx.workspace_id) as conn:
        current = await _fetch_profile(conn, ctx.workspace_id, profile_id)
        # Effective, not submitted: a body that flips only `is_default` still has
        # to be judged against the modality already stored, and one that flips
        # only `modality` against the default flag already stored.
        _guard_chat_only_default(
            current.is_default if body.is_default is None else body.is_default,
            str(current.modality) if body.modality is None else body.modality,
        )
        name = body.name if body.name is not None else current.name
        if body.name is not None:
            await _check_name_free(conn, ctx.workspace_id, body.name, exclude_id=profile_id)

        credential_id = str(current.credential_id) if current.credential_id else None
        if body.api_key == "" or body.aws_credential == {}:
            await _drop_credential(conn, ctx.workspace_id, credential_id)
            credential_id = None
        elif body.api_key is not None:
            credential_id = await _store_model_credential(
                conn, _crypto(deps), ctx.workspace_id, name, body.api_key, "api_key", credential_id
            )
        elif body.aws_credential is not None:
            plaintext = _validate_aws_credential(body.aws_credential)
            credential_id = await _store_model_credential(
                conn, _crypto(deps), ctx.workspace_id, name, plaintext, "aws_sigv4", credential_id
            )

        if body.is_default:
            await _clear_default(conn, ctx.workspace_id)
        await conn.execute(
            text(
                "UPDATE model_profiles SET"
                " name = :name,"
                " provider = COALESCE(:provider, provider),"
                " model = COALESCE(:model, model),"
                " params = COALESCE(CAST(:params AS jsonb), params),"
                " credential_id = :credential_id,"
                " is_default = COALESCE(:is_default, is_default),"
                " modality = COALESCE(:modality, modality),"
                " updated_at = now()"
                " WHERE id = :id AND workspace_id = :ws"
            ),
            {
                "name": name,
                "provider": body.provider,
                "model": body.model,
                "params": None if body.params is None else json.dumps(body.params),
                "credential_id": credential_id,
                "is_default": body.is_default,
                "modality": body.modality,
                "id": profile_id,
                "ws": ctx.workspace_id,
            },
        )
        row = await _fetch_profile(conn, ctx.workspace_id, profile_id)
    return _profile_out(row)


@models_router.delete("/{profile_id}", status_code=204)
async def delete_profile(profile_id: str, ctx: WorkspaceDep, deps: DepsDep) -> Response:
    async with _tx(deps, ctx.workspace_id) as conn:
        row = await _fetch_profile(conn, ctx.workspace_id, profile_id)
        # The FK is ON DELETE SET NULL — remove the orphaned key material too.
        credential_id = str(row.credential_id) if row.credential_id else None
        await conn.execute(
            text("DELETE FROM model_profiles WHERE id = :id AND workspace_id = :ws"),
            {"id": profile_id, "ws": ctx.workspace_id},
        )
        await _drop_credential(conn, ctx.workspace_id, credential_id)
    return Response(status_code=204)


@models_router.post("/{profile_id}/test")
async def test_profile(profile_id: str, ctx: WorkspaceDep, deps: DepsDep) -> TestConnectionResult:
    """The models-page "Test connection" button. The probe runs **on a worker**
    (CHG-B3): `api` holds no provider credentials (§7), so it only validates the
    profile row exists, then drives `TestConnectionWorkflow` on `tq-crew`, which
    resolves + decrypts the credential inside the worker. Provider `fake`
    short-circuits here — it is the mock seam itself, nothing to probe."""
    async with _tx(deps, ctx.workspace_id) as conn:
        # Existence check only — no decrypt in the api process.
        row = await _fetch_profile(conn, ctx.workspace_id, profile_id)
        if row.provider == FAKE_PROVIDER:
            return TestConnectionResult(ok=True, message="connected", latency_ms=0)

    if deps.temporal is None:
        raise ApiError(500, "internal", "temporal is unavailable")

    from tamtree_engine.runtime import TQ_CREW
    from tamtree_engine.temporal import TestConnectionInput, TestConnectionWorkflow
    from temporalio.client import WorkflowFailureError
    from temporalio.service import RPCError

    try:
        result = await deps.temporal.execute_workflow(
            TestConnectionWorkflow.run,
            TestConnectionInput(workspace_id=ctx.workspace_id, profile_id=profile_id),
            id=f"model-test-{profile_id}-{uuid7()}",
            task_queue=TQ_CREW,
            execution_timeout=timedelta(seconds=15),
        )
    except (WorkflowFailureError, RPCError, TimeoutError):
        # No worker is polling tq-crew (or it did not answer in time): the
        # workflow hits its execution timeout. Surface it as a friendly result,
        # not a 500 — the UI shows the provider/probe message in plain language.
        return TestConnectionResult(
            ok=False, message="worker did not respond — is a worker running?", latency_ms=0
        )
    return TestConnectionResult(ok=result.ok, message=result.message, latency_ms=result.latency_ms)
