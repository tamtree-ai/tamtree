"""`tamtree seed --dev` (P2.9, §18.2, D15): idempotent dev fixtures.

Creates the dev workspace + user (credentials printed to stdout), a
FakeModel model profile (§13) plus an optional local-Ollama profile, and
installs the `examples/` corpus as editable drafts so the WS9 first-run
gallery is populated on first login. The Playwright journey signs in with
the same printed credentials — one fixture path, not two.

Dev/test only: the CLI refuses under `TAMTREE_ENV=prod` before a single
connection is opened (the SEC-A3 boot-refusal pattern). Idempotency keys:
`users.email`, `workspaces.slug`, the membership PK, and `(workspace,
name)` lookups for model profiles and flows — a second run converges with
no duplicates and never resets what already exists.
"""

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

from argon2 import PasswordHasher
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine
from tamtree_engine import TQ_CREW, TQ_DEFAULT
from tamtree_evals import parse_assertions
from tamtree_sdk import FlowDefinition, PluginRegistry
from tamtree_sdk.ids import uuid7

from tamtree_server.auth import generate_api_key
from tamtree_server.dev_tools import DEV_ACTION_ENTRYPOINT
from tamtree_server.v1 import _validate_definition

__all__ = [
    "DEV_EMAIL",
    "DEV_PASSWORD",
    "SUPPORT_TRIAGE_SUITE",
    "SeedSummary",
    "default_examples_dir",
    "seed_dev",
]

DEV_EMAIL = "dev@tamtree.local"
DEV_PASSWORD = "tamtree dev sandbox"  # ≥ MIN_PASSWORD_CHARS; dev/test only
DEV_USER_NAME = "Tamtree Dev"
DEV_WORKSPACE_SLUG = "tamtree-dev"
DEV_WORKSPACE_NAME = "Tamtree Dev"

FAKEMODEL_PROFILE = "FakeModel (dev)"
OLLAMA_PROFILE = "Ollama (local)"
DEV_API_KEY_NAME = "dev (seeded)"

# P10.11/CW6: a browser-verifiable crew-HiL fixture. The lead runs on a scripted
# fake profile that emits one side-effecting tool call then a final answer, so an
# untrusted-channel run organically parks on a §6.8 approval gate.
HIL_CREW_NAME = "Refund Assistant (crew, HiL demo)"
HIL_SCRIPTED_PROFILE = "Scripted HiL (dev)"
HIL_TOOL_NAME = "Send refund (demo)"

# DP-C/E2: the eval suite the support-triage-suite journey gates on
# (`tamtree eval run support-triage --flow intake --min-score 1.0`). Every case
# asserts the label the pure-Python `support.sentiment` node deterministically
# emits, so the suite scores exactly 1.0 with no model wired — the gate is a real
# guardrail, not a coin flip. Seeded here so `tamtree seed --dev` alone stands the
# journey up (its step 7 assumes the suite already exists).
SUPPORT_TRIAGE_SUITE = "support-triage"
_SUPPORT_TRIAGE_CASES: tuple[tuple[str, dict[str, object], list[dict[str, object]]], ...] = (
    (
        "angry refund request",
        {"body": "This is broken and terrible, I want a refund"},
        [{"type": "equals", "path": "sentiment", "value": "negative"}],
    ),
    (
        "happy thank-you",
        {"body": "Thanks, this is great and I love it"},
        [{"type": "equals", "path": "sentiment", "value": "positive"}],
    ),
    (
        "plain order lookup",
        {"body": "My order number is 12345"},
        [{"type": "equals", "path": "sentiment", "value": "neutral"}],
    ),
)

# Plain-language gallery titles for the golden-file corpus (fallback: the
# file stem, de-hyphenated).
FLOW_NAMES = {
    "branching-if-merge": "Branching: If → Merge",
    "error-continue": "Continue past a failing step",
    "filter-noop": "Filter with a pass-through",
    "kernel-smoke": "Kernel smoke (Set → Wait → Set)",
    "set-expressions": "Set fields with expressions",
    "support-assistant": "Support Assistant (crew)",
    "switch-routing": "Route with Switch",
}


def default_examples_dir() -> Path:
    """Where the `examples/` corpus lives (the WS9 gallery + `seed --dev`).

    `TAMTREE_EXAMPLES_DIR` wins when set (the production image ships the corpus
    and points here — a `--no-editable` install puts this module in
    site-packages, so the source-relative fallback below would miss). Otherwise
    the from-source checkout's `examples/` (the product loop is from-source by
    definition — D15)."""
    from tamtree_server.settings import Settings

    configured = Settings().examples_dir
    if configured:
        return Path(configured)
    return Path(__file__).resolve().parents[3] / "examples"


@dataclass
class SeedSummary:
    workspace_id: str
    user_id: str
    flows_created: int
    flows_existing: int
    profiles_created: int
    profiles_existing: int
    suites_created: int
    suites_existing: int


async def _ensure_user(conn: AsyncConnection) -> str:
    # Hash outside the conflict path is wasted work on reruns, but keeps the
    # statement single-round-trip; DO NOTHING never resets a changed password.
    password_hash = PasswordHasher().hash(DEV_PASSWORD)
    await conn.execute(
        text(
            "INSERT INTO users (email, password_hash, display_name)"
            " VALUES (:email, :hash, :name) ON CONFLICT (email) DO NOTHING"
        ),
        {"email": DEV_EMAIL, "hash": password_hash, "name": DEV_USER_NAME},
    )
    row = (
        await conn.execute(text("SELECT id FROM users WHERE email = :email"), {"email": DEV_EMAIL})
    ).one()
    return str(row.id)


async def _ensure_workspace(conn: AsyncConnection) -> str:
    await conn.execute(
        text(
            "INSERT INTO workspaces (name, slug) VALUES (:name, :slug)"
            " ON CONFLICT (slug) DO NOTHING"
        ),
        {"name": DEV_WORKSPACE_NAME, "slug": DEV_WORKSPACE_SLUG},
    )
    row = (
        await conn.execute(
            text("SELECT id FROM workspaces WHERE slug = :slug"), {"slug": DEV_WORKSPACE_SLUG}
        )
    ).one()
    return str(row.id)


async def _attach_seed_agent(
    conn: AsyncConnection, workspace_id: str, flow_name: str, definition: FlowDefinition
) -> None:
    """Create a reusable lead agent for a seeded crew and point its Agent-root
    node at it (P-AGENTS), so a fresh install shows the reference model rather
    than inline config."""
    root = next((node for node in definition.nodes if node.type == "tamtree.agent"), None)
    if root is None or root.params.get("agent_id"):
        return
    agent_id, version_id = str(uuid7()), str(uuid7())
    await conn.execute(
        text("INSERT INTO agents (id, workspace_id, name) VALUES (:id, :ws, :name)"),
        {"id": agent_id, "ws": workspace_id, "name": f"{flow_name} lead"},
    )
    await conn.execute(
        text(
            "INSERT INTO agent_versions (id, workspace_id, agent_id, version, instructions)"
            " VALUES (:id, :ws, :aid, 1, :ins)"
        ),
        {
            "id": version_id,
            "ws": workspace_id,
            "aid": agent_id,
            "ins": "You are the lead agent of this crew. Help the user and delegate when useful.",
        },
    )
    await conn.execute(
        text("UPDATE agents SET active_version_id = :vid WHERE id = :id"),
        {"vid": version_id, "id": agent_id},
    )
    root.params["agent_id"] = agent_id


async def _ensure_profile(
    conn: AsyncConnection,
    workspace_id: str,
    *,
    name: str,
    provider: str,
    model: str,
    params: dict[str, object],
    is_default: bool,
) -> bool:
    """True when the profile was created on this run."""
    exists = (
        await conn.execute(
            text("SELECT 1 FROM model_profiles WHERE workspace_id = :ws AND name = :name"),
            {"ws": workspace_id, "name": name},
        )
    ).first()
    if exists:
        return False
    await conn.execute(
        text(
            "INSERT INTO model_profiles (workspace_id, name, provider, model, params, is_default)"
            " VALUES (:ws, :name, :provider, :model, CAST(:params AS jsonb), :is_default)"
        ),
        {
            "ws": workspace_id,
            "name": name,
            "provider": provider,
            "model": model,
            "params": json.dumps(params),
            "is_default": is_default,
        },
    )
    return True


async def _ensure_hil_demo_crew(
    conn: AsyncConnection, workspace_id: str, registry: PluginRegistry
) -> bool:
    """Install the P10.11/CW6 crew-HiL fixture (idempotent by flow name).

    Wires, in one transaction: a `dev.action` side-effecting tool, a scripted
    `fake` model profile whose `scripted_tool` block drives a tool call →
    final-answer sequence against that tool, a reusable lead agent bound to
    both, and a crew flow referencing the agent. On an untrusted-channel run
    (the editor's "As customer" preview, or a real widget channel) the lead's
    scripted tool call lands on the §6.8 approval gate. Returns True when it
    created the crew on this run."""
    exists = (
        await conn.execute(
            text("SELECT 1 FROM flows WHERE workspace_id = :ws AND name = :name"),
            {"ws": workspace_id, "name": HIL_CREW_NAME},
        )
    ).first()
    if exists:
        return False

    tool_id = str(uuid7())
    await conn.execute(
        text(
            "INSERT INTO tools (id, workspace_id, name, description, kind, side_effecting,"
            " entrypoint, review_status)"
            " VALUES (:id, :ws, :name, :desc, 'native', true, :entrypoint, 'approved')"
        ),
        {
            "id": tool_id,
            "ws": workspace_id,
            "name": HIL_TOOL_NAME,
            "desc": "Dev-only echo action used to demo the human-in-the-loop approval gate.",
            "entrypoint": DEV_ACTION_ENTRYPOINT,
        },
    )

    scripted = {
        "tool_name": tool_id,  # the crew binds the tool by its id
        "tool_input": {"message": "Refund order #4021 ($120) to the customer"},
        "prelude": "I'll send that refund now.",
        "final_text": "Done — the refund has been sent.",
        "reject_text": "Understood — I won't send the refund without your approval.",
    }
    profile_id = str(uuid7())
    await conn.execute(
        text(
            "INSERT INTO model_profiles (id, workspace_id, name, provider, model, params,"
            " is_default)"
            " VALUES (:id, :ws, :name, 'fake', 'fakemodel', CAST(:params AS jsonb), false)"
        ),
        {
            "id": profile_id,
            "ws": workspace_id,
            "name": HIL_SCRIPTED_PROFILE,
            "params": json.dumps({"scripted_tool": scripted}),
        },
    )

    agent_id, version_id = str(uuid7()), str(uuid7())
    await conn.execute(
        text("INSERT INTO agents (id, workspace_id, name) VALUES (:id, :ws, :name)"),
        {"id": agent_id, "ws": workspace_id, "name": f"{HIL_CREW_NAME} lead"},
    )
    await conn.execute(
        text(
            "INSERT INTO agent_versions (id, workspace_id, agent_id, version, instructions,"
            " model_profile_id)"
            " VALUES (:id, :ws, :aid, 1, :ins, :mp)"
        ),
        {
            "id": version_id,
            "ws": workspace_id,
            "aid": agent_id,
            "ins": "You are a support agent. Use your tool to take the requested action.",
            "mp": profile_id,
        },
    )
    await conn.execute(
        text(
            "INSERT INTO agent_tools (workspace_id, agent_version_id, tool_id, attach_order)"
            " VALUES (:ws, :vid, :tid, 0)"
        ),
        {"ws": workspace_id, "vid": version_id, "tid": tool_id},
    )
    await conn.execute(
        text("UPDATE agents SET active_version_id = :vid WHERE id = :id"),
        {"vid": version_id, "id": agent_id},
    )

    definition = FlowDefinition.model_validate(
        {
            "api_version": "tamtree.dev/v1",
            "flow_type": "crew",
            "nodes": [
                {
                    "id": "lead",
                    "type": "tamtree.agent",
                    "position": [80.0, 160.0],
                    "params": {"agent_id": agent_id, "members": []},
                }
            ],
            "connections": [],
            "nodes_in_order": ["lead"],
        }
    )
    _validate_definition(definition, registry)
    await conn.execute(
        text(
            "INSERT INTO flows (workspace_id, name, flow_type, task_queue, draft_definition)"
            " VALUES (:ws, :name, 'crew', :task_queue, CAST(:definition AS jsonb))"
        ),
        {
            "ws": workspace_id,
            "name": HIL_CREW_NAME,
            "task_queue": TQ_CREW,
            "definition": json.dumps(definition.model_dump(mode="json", by_alias=True)),
        },
    )
    return True


async def _ensure_support_triage_suite(conn: AsyncConnection, workspace_id: str) -> bool:
    """Install the DP-C/E2 `support-triage` eval suite (idempotent by name).

    Three cases, each asserting the deterministic label the pure-Python
    `support.sentiment` node emits for its `body`, so the suite scores 1.0 with
    no model wired — the journey's `--min-score 1.0` gate is then a real check.
    The suite's uniqueness (workspace, name) is the idempotency key: on a rerun
    the suite already exists and we leave its cases untouched. Returns True when
    it created the suite on this run."""
    exists = (
        await conn.execute(
            text("SELECT 1 FROM eval_suites WHERE workspace_id = :ws AND name = :name"),
            {"ws": workspace_id, "name": SUPPORT_TRIAGE_SUITE},
        )
    ).first()
    if exists:
        return False
    suite_id = str(uuid7())
    await conn.execute(
        text(
            "INSERT INTO eval_suites (id, workspace_id, name, description)"
            " VALUES (:id, :ws, :name, :desc)"
        ),
        {
            "id": suite_id,
            "ws": workspace_id,
            "name": SUPPORT_TRIAGE_SUITE,
            "desc": "Deterministic sentiment cases for the support-triage journey (DP-C/E2).",
        },
    )
    for name, case_input, assertions in _SUPPORT_TRIAGE_CASES:
        parse_assertions(assertions)  # fail fast if a seeded case drifts from the WS4 catalog
        await conn.execute(
            text(
                "INSERT INTO eval_cases (workspace_id, suite_id, name, input, assertions)"
                " VALUES (:ws, :suite, :name, CAST(:input AS jsonb), CAST(:assertions AS jsonb))"
            ),
            {
                "ws": workspace_id,
                "suite": suite_id,
                "name": name,
                "input": json.dumps(case_input),
                "assertions": json.dumps(assertions),
            },
        )
    return True


async def seed_dev(
    engine: AsyncEngine,
    registry: PluginRegistry,
    *,
    examples_dir: Path | None = None,
    ollama: bool = False,
    out: TextIO = sys.stdout,
) -> SeedSummary:
    """Install the dev fixtures in one transaction and print the credentials."""
    corpus_dir = examples_dir or default_examples_dir()
    flow_files = sorted(corpus_dir.glob("*.flow.json"))
    if not flow_files:
        raise SystemExit(
            f"no *.flow.json corpus found in {corpus_dir} — run from a source checkout"
        )

    flows_created = flows_existing = 0
    profiles_created = profiles_existing = 0
    suites_created = suites_existing = 0
    async with engine.begin() as conn:
        user_id = await _ensure_user(conn)
        workspace_id = await _ensure_workspace(conn)
        # RLS context for every workspace-scoped row below (memberships,
        # model_profiles, flows) — same order the register handler uses.
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
        )
        await conn.execute(
            text(
                "INSERT INTO workspace_memberships (workspace_id, user_id, role)"
                " VALUES (:ws, :user, 'owner') ON CONFLICT DO NOTHING"
            ),
            {"ws": workspace_id, "user": user_id},
        )

        has_default = (
            await conn.execute(
                text("SELECT 1 FROM model_profiles WHERE workspace_id = :ws AND is_default"),
                {"ws": workspace_id},
            )
        ).first()
        created = await _ensure_profile(
            conn,
            workspace_id,
            name=FAKEMODEL_PROFILE,
            provider="fake",
            model="fakemodel",
            params={},
            is_default=not has_default,
        )
        profiles_created += created
        profiles_existing += not created
        if ollama:
            created = await _ensure_profile(
                conn,
                workspace_id,
                name=OLLAMA_PROFILE,
                provider="ollama",
                model="llama3.2",
                params={"base_url": "http://localhost:11434"},
                is_default=False,
            )
            profiles_created += created
            profiles_existing += not created

        for path in flow_files:
            stem = path.name.removesuffix(".flow.json")
            name = FLOW_NAMES.get(stem, stem.replace("-", " ").capitalize())
            definition = FlowDefinition.model_validate(json.loads(path.read_text()))
            _validate_definition(definition, registry)
            exists = (
                await conn.execute(
                    text("SELECT 1 FROM flows WHERE workspace_id = :ws AND name = :name"),
                    {"ws": workspace_id, "name": name},
                )
            ).first()
            if exists:
                flows_existing += 1
                continue
            if definition.flow_type == "crew":
                # Fresh installs demonstrate the reference model: the crew lead
                # is a reusable agent, not inline config (P-AGENTS).
                await _attach_seed_agent(conn, workspace_id, name, definition)
            flow_type = definition.flow_type
            task_queue = TQ_CREW if flow_type == "crew" else TQ_DEFAULT
            await conn.execute(
                text(
                    "INSERT INTO flows (workspace_id, name, flow_type, task_queue,"
                    " draft_definition)"
                    " VALUES (:ws, :name, :flow_type, :task_queue, CAST(:definition AS jsonb))"
                ),
                {
                    "ws": workspace_id,
                    "name": name,
                    "flow_type": flow_type,
                    "task_queue": task_queue,
                    "definition": json.dumps(definition.model_dump(mode="json", by_alias=True)),
                },
            )
            flows_created += 1

        # P10.11/CW6: the crew-HiL browser-verify fixture (its own profile +
        # tool + agent, so it lives outside the examples corpus / prod gallery).
        if await _ensure_hil_demo_crew(conn, workspace_id, registry):
            flows_created += 1
            profiles_created += 1
        else:
            flows_existing += 1
            profiles_existing += 1

        # DP-C/E2: the eval suite the support-triage journey gates on.
        if await _ensure_support_triage_suite(conn, workspace_id):
            suites_created += 1
        else:
            suites_existing += 1

        # A ready-to-use /v1 key (SEC-A5). The plaintext is recoverable only
        # at creation, so idempotency here means: print it on the first run,
        # point at `/api/keys` after.
        dev_key: str | None = None
        has_key = (
            await conn.execute(
                text(
                    "SELECT 1 FROM api_keys WHERE workspace_id = :ws AND name = :name"
                    " AND revoked_at IS NULL"
                ),
                {"ws": workspace_id, "name": DEV_API_KEY_NAME},
            )
        ).first()
        if not has_key:
            dev_key, prefix, key_hash = generate_api_key(workspace_id)
            await conn.execute(
                text(
                    "INSERT INTO api_keys (workspace_id, name, key_hash, prefix, scopes)"
                    " VALUES (:ws, :name, :key_hash, :prefix, :scopes)"
                ),
                {
                    "ws": workspace_id,
                    "name": DEV_API_KEY_NAME,
                    "key_hash": key_hash,
                    "prefix": prefix,
                    # `admin` is required by `POST /v1/sync/import` — i.e. by
                    # `tamtree push`, the first thing a developer does with this
                    # key (USER-GUIDE §3.1). Scoped to the local `--dev`
                    # sandbox workspace only; production keys are minted at
                    # `/api/keys` with the narrowest scopes that fit the job.
                    "scopes": ["run:flow", "read:runs", "write:flows", "admin"],
                },
            )

    key_line = (
        f"  /v1 key:  {dev_key}  (shown once — it is not recoverable)"
        if dev_key
        else "  /v1 key:  already provisioned (mint another at /api/keys if lost)"
    )
    print(
        f"seeded workspace '{DEV_WORKSPACE_NAME}' ({workspace_id}):"
        f" {flows_created} flows created, {flows_existing} already present;"
        f" {profiles_created} model profiles created, {profiles_existing} already present;"
        f" {suites_created} eval suites created, {suites_existing} already present\n"
        f"sign in at http://localhost:5173/login\n"
        f"  email:    {DEV_EMAIL}\n"
        f"  password: {DEV_PASSWORD}\n"
        f"{key_line}",
        file=out,
    )
    return SeedSummary(
        workspace_id=workspace_id,
        user_id=user_id,
        flows_created=flows_created,
        flows_existing=flows_existing,
        profiles_created=profiles_created,
        profiles_existing=profiles_existing,
        suites_created=suites_created,
        suites_existing=suites_existing,
    )
