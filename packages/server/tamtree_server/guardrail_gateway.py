"""P7.1 `GuardrailGateway` (WS4) backed by Postgres — the one server object
both guardrail tiers and the crew middleware share: workspace rule overrides
(`guardrails` merged with `agent_guardrails`), the LLM judge bound to the
workspace's `guardrail_model_profile` setting, the append-only
`guardrail_events` writer, and the async-tier context loaders (kb chunk
texts, policy documents).

Every statement runs inside a transaction carrying `app.workspace_id`
(RLS, §10.1); the worker roles hold SELECT on the config tables and INSERT
on `guardrail_events` (0022) — plus UPDATE on `runs` since 0002, which is what
lets the same write roll the verdict onto `runs.trust_status` (OB2-T8) without
a second connection. The judge lazily imports the LiteLLM router
glue from `tamtree_ai.models` — pipeline-only workers that never hit a judge
detector never load it.
"""

import json
from collections.abc import Awaitable, Callable
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine
from tamtree_sdk.guardrails import GuardrailEventRecord, GuardrailRule

from tamtree_server import telemetry
from tamtree_server.trust import TRUST_STATUS_LADDER, trust_status_for_action

__all__ = ["PgGuardrailGateway"]

_JUDGE_SETTING = "guardrail_model_profile"


class PgGuardrailGateway:
    def __init__(self, engine: AsyncEngine, *, models: Any = None) -> None:
        # `models` is the boot-time ModelResolver (decrypts profile keys);
        # None disables the judge (local detectors still run).
        self._engine = engine
        self._models = models

    @staticmethod
    async def _begin(conn: AsyncConnection, workspace_id: str) -> None:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
            {"workspace_id": workspace_id},
        )

    @staticmethod
    def _rule(row: Any) -> GuardrailRule:
        config = row.config
        if isinstance(config, str):
            config = json.loads(config)
        return GuardrailRule(
            detector=row.detector,
            enabled=row.enabled,
            action=row.action,
            fail_closed=row.fail_closed,
            tier_override=row.tier_override,
            config=config if isinstance(config, dict) else {},
        )

    async def rules(
        self, workspace_id: str, *, agent_version_id: str | None = None
    ) -> list[GuardrailRule]:
        """Workspace override rows, with the agent version's rows (when
        given) winning per detector — WS4 "workspace defaults, overridable
        per agent". P7.2 carve-out: while the workspace has a mandatory
        policy, no override at any scope may disable `policy_compliance` or
        soften its action away from the verdict's own block."""
        async with self._engine.begin() as conn:
            await self._begin(conn, workspace_id)
            merged: dict[str, GuardrailRule] = {}
            rows = await conn.execute(
                text(
                    "SELECT detector, enabled, action, fail_closed, tier_override, config"
                    " FROM guardrails WHERE workspace_id = :workspace_id"
                ),
                {"workspace_id": workspace_id},
            )
            for row in rows:
                merged[row.detector] = self._rule(row)
            if agent_version_id is not None:
                rows = await conn.execute(
                    text(
                        "SELECT detector, enabled, action, fail_closed, tier_override, config"
                        " FROM agent_guardrails WHERE agent_version_id = :agent_version_id"
                    ),
                    {"agent_version_id": agent_version_id},
                )
                for row in rows:
                    merged[row.detector] = self._rule(row)
            has_mandatory = (
                await conn.execute(
                    text(
                        "SELECT EXISTS (SELECT 1 FROM policies"
                        " WHERE workspace_id = :workspace_id AND enforcement = 'mandatory')"
                    ),
                    {"workspace_id": workspace_id},
                )
            ).scalar_one()
        if has_mandatory:
            prior = merged.get("policy_compliance")
            merged["policy_compliance"] = GuardrailRule(
                detector="policy_compliance",
                enabled=True,
                action=None,  # the detector's own verdict blocks on mandatory
                fail_closed=prior.fail_closed if prior is not None else False,
                tier_override=prior.tier_override if prior is not None else None,
                config=prior.config if prior is not None else {},
            )
        return list(merged.values())

    async def judge(self, workspace_id: str) -> Callable[[str, str], Awaitable[str]] | None:
        """One async `(system, user) -> completion_text` bound to the
        workspace's judge profile, or None when the setting is unset or the
        profile no longer resolves (judge detectors then fail open)."""
        async with self._engine.begin() as conn:
            await self._begin(conn, workspace_id)
            row = (
                await conn.execute(
                    text(
                        "SELECT settings->>:key AS profile_name"
                        " FROM workspaces WHERE id = :workspace_id"
                    ),
                    {"key": _JUDGE_SETTING, "workspace_id": workspace_id},
                )
            ).first()
        profile_name = row.profile_name if row is not None else None
        if not profile_name or self._models is None:
            return None
        raw = await self._models.resolve_profile(workspace_id, str(profile_name))
        if raw is None:
            return None

        async def _complete(system: str, user: str) -> str:
            # Lazy: litellm loads only when a judge detector actually runs.
            from tamtree_ai.models import ModelProfile, build_router

            profile = ModelProfile.model_validate(raw)
            router = build_router([profile])
            response = await router.acompletion(
                model=profile.name,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            )
            return str(response.choices[0].message.content or "")

        return _complete

    async def record_event(self, record: GuardrailEventRecord) -> None:
        async with self._engine.begin() as conn:
            await self._begin(conn, record.workspace_id)
            # OB2-T3: `RETURNING id` because the row is the only stable identity
            # a decision has — the record carries no sequence, and its shape
            # repeats when one detector fires twice in a step. The id keys the
            # verdict's span, so a re-export lands on the same span rather than
            # showing the decision twice.
            event_id = (
                await conn.execute(
                    text(
                        # OB2-T7: `flow_id`/`flow_version` ride the same
                        # statement — `model_dump()` already carries them, so
                        # attribution costs a column list, not a round trip.
                        "INSERT INTO guardrail_events"
                        " (workspace_id, run_id, step_id, flow_id, flow_version, detector,"
                        "  direction, tier, action, detail, confidence, detector_error)"
                        " VALUES (:workspace_id, :run_id, :step_id, :flow_id, :flow_version,"
                        "  :detector, :direction, :tier, :action, :detail, :confidence,"
                        "  :detector_error)"
                        " RETURNING id"
                    ),
                    record.model_dump(),
                )
            ).scalar_one()
            await self._raise_trust_status(conn, record)
        # OB2-T2/T3: both tiers land here, so this is the one place the trust
        # layer becomes visible to Prometheus and to exported traces. After the
        # commit and fail-soft on the telemetry side — observability never fails
        # a guardrail write, and never blocks the check that produced it.
        telemetry.record_guardrail_event(record, event_id=str(event_id))

    @staticmethod
    async def _raise_trust_status(conn: AsyncConnection, record: GuardrailEventRecord) -> None:
        """OB2-T8: roll this decision onto `runs.trust_status`, worst wins.

        In the same transaction as the INSERT — the rollup and the log entry
        are one fact, and a crash between them would leave a run whose status
        disagrees with its own decision log.

        One statement, and the comparison is in the `WHERE`: `array_position`
        over the ladder means the update simply does not match when the run is
        already at or above this rung, so concurrent tiers cannot lose a
        verdict to a read-then-write race (the row lock serialises them and the
        loser re-evaluates against the committed value).

        A detector error raises nothing (`trust_status_for_action` returns None
        for `allow`), and a decision with no run has no run to roll up. The
        update deliberately does **not** exclude terminal runs: the async tier
        legitimately escalates a run that already finished, which is precisely
        when an operator most needs the rollup to say so.
        """
        status = trust_status_for_action(record.action)
        if status is None or not record.run_id:
            return
        await conn.execute(
            text(
                "UPDATE runs SET trust_status = :status, updated_at = now()"
                " WHERE id = CAST(:run_id AS uuid)"
                " AND array_position(CAST(:ladder AS text[]), trust_status)"
                "   < array_position(CAST(:ladder AS text[]), :status)"
            ),
            {"status": status, "run_id": record.run_id, "ladder": list(TRUST_STATUS_LADDER)},
        )

    async def chunk_texts(self, workspace_id: str, chunk_ids: list[str]) -> list[str]:
        if not chunk_ids:
            return []
        async with self._engine.begin() as conn:
            await self._begin(conn, workspace_id)
            rows = await conn.execute(
                text(
                    "SELECT text FROM kb_chunks"
                    " WHERE workspace_id = :workspace_id AND id = ANY(:ids)"
                ),
                {"workspace_id": workspace_id, "ids": chunk_ids},
            )
            return [str(row.text) for row in rows]

    async def policy_docs(self, workspace_id: str) -> list[dict[str, Any]]:
        async with self._engine.begin() as conn:
            await self._begin(conn, workspace_id)
            rows = await conn.execute(
                text(
                    "SELECT p.name, p.enforcement, v.content_md"
                    " FROM policies p"
                    " JOIN policy_versions v ON v.id = p.active_version_id"
                    " WHERE p.workspace_id = :workspace_id"
                    " ORDER BY p.name"
                ),
                {"workspace_id": workspace_id},
            )
            return [
                {
                    "name": str(row.name),
                    "enforcement": str(row.enforcement),
                    "content": str(row.content_md),
                }
                for row in rows
            ]
