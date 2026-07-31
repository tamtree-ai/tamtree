"""P4.2 AI nodes (WS3): LLM Chat (streams `TokenEvent`s), Embed, and
Classify/Extract (JSON-schema structured output with one validation retry —
the WS4 `schema` guardrail shape: regenerate x1, then fail).

A first-party plugin like `tamtree_nodes` — registered through the
`tamtree.nodes` entry point, resolved only via the registry (§20.2 rule 4).
Single-call nodes: manifest kind `ai_root` routes them to `run_agent_step`
(§6.5), with per-item param resolution (§6.6) and the profile coming from
`ctx.model_profile()` (workspace default when the param is blank).

Model access is the LiteLLM Router only (`models.py`). The langchain
adapter (`providers.py`) is the P4.3 crew harness's entry point — pulling
it in here would drag langchain into every worker that only runs pipelines.
"""

import json
from datetime import UTC, datetime
from typing import Any, ClassVar

import jsonschema
from litellm.router import Router
from tamtree_sdk import ExecutionContext, Item, NodeManifest
from tamtree_sdk.events import TokenEvent

from tamtree_ai.cascade import CascadeExhaustedError, run_cascade
from tamtree_ai.embeddings import FAKE_EMBED_DIMS, fake_embedding
from tamtree_ai.models import FAKE_PROVIDER, ModelProfile, build_router
from tamtree_ai.prompt import PromptAssemblyInput, assemble_system_prompt, wrap_untrusted
from tamtree_ai.skillmd import skill_bodies

__all__ = [
    "AI_NODES",
    "FAKE_EMBED_DIMS",
    "AgentNode",
    "AgentStepNode",
    "ClassifyNode",
    "EmbedNode",
    "ExtractNode",
    "LlmChatNode",
]

_MAX_SCHEMA_ATTEMPTS = 2  # first call + one validation retry (WS4 `schema` row)


def _manifest(**overrides: Any) -> NodeManifest:
    base: dict[str, Any] = {
        "display_name": "",
        "description": "",
        "category": "AI",
        "kind": "ai_root",
        "inputs": [{"name": "main"}],
        "outputs": [{"name": "main"}],
        "params": [],
    }
    return NodeManifest.model_validate(base | overrides)


_PROFILE_PARAM: dict[str, Any] = {
    "name": "model_profile",
    "label": "Model",
    "type": "string",
    "description": "Model profile name; blank uses the workspace default.",
}

# P6.6: a tier routes this node through the workspace routing rule (cascade).
# A set `model_profile` pins one profile and wins over the tier.
_TIER_PARAM: dict[str, Any] = {
    "name": "model_tier",
    "label": "Routing tier",
    "type": "options",
    "options": [
        {"label": "Default (use model above)", "value": ""},
        {"label": "Fast", "value": "fast"},
        {"label": "Balanced", "value": "balanced"},
        {"label": "Deep", "value": "deep"},
    ],
    "default": "",
    "description": (
        "Route this step through the workspace routing rule for the tier, "
        "cascading across its models. Ignored when a specific model is set above."
    ),
}


async def _resolve_profile(ctx: ExecutionContext, item: Item) -> ModelProfile:
    name = ctx.param("model_profile", item=item)
    return ModelProfile.model_validate(await ctx.model_profile(name or None))


async def _resolve_route(ctx: ExecutionContext, item: Item) -> list[ModelProfile]:
    """P6.6: the ordered profile candidates for this item — a pinned
    `model_profile` (single candidate), else the `model_tier` route, else the
    workspace default. Model calls cascade across them, failing over to the
    next on a provider error (structured nodes also fail over on a schema
    failure). One candidate = the pre-P6.6 single-profile path."""
    name_val = ctx.param("model_profile", item=item)
    tier_val = ctx.param("model_tier", item=item)
    name = str(name_val) if name_val else None
    tier = str(tier_val) if tier_val else None
    profiles = await ctx.model_route(tier=tier, name=name)
    return [ModelProfile.model_validate(profile) for profile in profiles]


class _RouterCache:
    """One single-profile Router per profile id within one execute() —
    profiles can vary per item through expressions, but the common case is
    one profile for the whole batch."""

    def __init__(self) -> None:
        self._routers: dict[str, Router] = {}

    def get(self, profile: ModelProfile) -> Router:
        router = self._routers.get(profile.id)
        if router is None:
            router = build_router([profile])
            self._routers[profile.id] = router
        return router


def _require_text(ctx: ExecutionContext, name: str, item: Item) -> str:
    value = ctx.param(name, item=item)
    if not isinstance(value, str) or not value:
        raise ValueError(f"{name!r} must resolve to a non-empty string")
    return value


def _token_event(ctx: ExecutionContext, delta: str) -> TokenEvent:
    # seq is stamped by the publisher (§6.10); tokens are best-effort.
    return TokenEvent(
        run_id=ctx.run_id, seq=0, ts=datetime.now(UTC), step_id=ctx.node_id, delta=delta
    )


async def _stream_reply(
    ctx: ExecutionContext,
    routers: "_RouterCache",
    route: list[ModelProfile],
    messages: list[Any],
) -> tuple[ModelProfile, list[str], int, int]:
    """Stream a reply across the route (P6.6). Fails over to the next profile
    only when a candidate errors BEFORE its first token — once a token has
    streamed to the caller it cannot be unsent, so a mid-stream error
    propagates. A single-profile route is the pre-P6.6 path.

    Shared by LLM Chat and the Agent step: the two differ in how they build
    `messages`, not in how a reply reaches the user."""
    last_error: Exception | None = None
    last_index = len(route) - 1
    for index, profile in enumerate(route):
        parts: list[str] = []
        tokens_in = tokens_out = 0
        emitted = False
        try:
            response = await routers.get(profile).acompletion(
                model=profile.name,
                messages=messages,
                stream=True,
                # LL1: request the final usage frame for OpenAI-style
                # providers (LiteLLM strips it where unsupported).
                stream_options={"include_usage": True},
            )
            async for chunk in response:
                usage = getattr(chunk, "usage", None)
                if usage is not None:
                    # last-wins: the final usage frame is authoritative, so
                    # a provider that repeats usage never double-counts.
                    tokens_in = int(getattr(usage, "prompt_tokens", 0) or 0)
                    tokens_out = int(getattr(usage, "completion_tokens", 0) or 0)
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta.content or ""
                if delta:
                    parts.append(delta)
                    emitted = True
                    await ctx.emit_event(_token_event(ctx, delta))
        except Exception as error:
            if emitted or index == last_index:
                raise
            last_error = error
            continue
        return profile, parts, tokens_in, tokens_out
    assert last_error is not None
    raise last_error


class AgentNode:
    name: ClassVar[str] = "tamtree.agent"
    manifest: ClassVar[NodeManifest] = _manifest(
        name="tamtree.agent",
        display_name="Agent",
        description=(
            "Lead agent for a crew — pick a reusable agent; configure members and loop limits here."
        ),
        params=[
            {
                "name": "agent_id",
                "label": "Agent",
                "type": "agent_reference",
                "description": (
                    "Reference a reusable agent; its instructions, model, persona,"
                    " policies, skills, tools, and knowledge define the lead."
                ),
            },
            {
                "name": "members",
                "label": "Members",
                "type": "json",
                "default": [],
                "description": (
                    "Named crew members; each becomes a delegate subagent that can carry its"
                    " own tools and skills (a side-effecting member tool parks on approval on"
                    " an untrusted channel, like the lead's). Pick a member's tools in the"
                    " panel — they are stored as ids and read from the tool catalog on every"
                    " run, so a tool that later starts needing approval gets it here too."
                ),
            },
            {
                "name": "max_iterations",
                "label": "Max iterations",
                "type": "number",
                "default": 40,
            },
            {
                "name": "segment_max_turns",
                "label": "Segment max turns",
                "type": "number",
                "default": 10,
            },
            {
                "name": "human_input_timeout_s",
                "label": "Human input timeout (seconds)",
                "type": "number",
                "default": 86_400.0,
            },
            {
                "name": "timeout_default",
                "label": "Timeout default message",
                "type": "string",
                "default": "No human reply arrived in time; continue with your best judgment.",
            },
        ],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        # Defense in depth: `plan_workflow` already refuses a crew lead planned
        # into a pipeline (non-retryable, same copy), and `CrewWorkflow` runs the
        # lead through the harness rather than dispatching it as an activity — so
        # this is unreachable in practice. `packages/ai` must not import
        # `temporalio` (§20.2), hence a plain exception rather than a
        # non-retryable `ApplicationError`.
        raise NotImplementedError(
            "this is a crew lead Agent, which only runs inside a crew workflow."
            " In a pipeline, use the Agent step node for a single agent call, or"
            " the Crew step to run a whole crew."
        )


def _item_text(item: Item) -> str:
    """The upstream item's text, for a blank `prompt`. Same key order the crew
    harness reads a trigger doc with (`_initial_message`), down to the JSON
    fallback — an agent sees the same thing whether it was handed the run's
    input or the previous step's output."""
    payload = item.json_
    for key in ("message", "text", "prompt"):
        value = payload.get(key)
        if isinstance(value, str) and value:
            return value
    return json.dumps(payload) if payload else ""


class AgentStepNode:
    """One reusable agent, called once per input item — the summarization step
    that needs no crew of its own.

    The referenced agent's `instructions`, `persona`, `policies` and pinned
    `skills` compose its system prompt through the same P4.7 assembly the crew
    lead uses; its `model_profile`/`model_tier` route the call. Deliberately
    absent, and not oversights to be "fixed" casually:

    - tools — the agent's `tools` are ignored here (Phase 3 adds a bounded
      read-only loop; nothing side-effecting may run without the §6.8 approval
      gate, which a pipeline step has no seam to park on);
    - `memory_mode` and `allow_general_subagents` — both crew-only. A pipeline
      step has no end-user to recall memories for and no subagents to permit;
    - knowledge, conversation history, human-in-the-loop — a step is one call
      in a graph, not a conversation.
    """

    name: ClassVar[str] = "tamtree.agent_step"
    manifest: ClassVar[NodeManifest] = _manifest(
        name="tamtree.agent_step",
        display_name="Agent step",
        description="Runs a reusable agent once — one input in, one reply out.",
        params=[
            {
                "name": "agent_id",
                "label": "Agent",
                "type": "agent_reference",
                "required": True,
                "description": (
                    "The reusable agent to run — its instructions, persona, policies,"
                    " skills and model define the call."
                ),
            },
            {
                "name": "prompt",
                "label": "Input",
                "type": "string",
                "default": "",
                "description": (
                    "What to send the agent. Supports expressions; blank sends the"
                    " incoming item's text."
                ),
            },
            _TIER_PARAM,
        ],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        routers = _RouterCache()
        # One resolve + one prompt assembly per distinct agent across the batch:
        # the config is the same for every item, and prompt assembly is
        # deterministic (P4.7).
        agents: dict[str, tuple[dict[str, Any], str]] = {}
        outputs: list[Item] = []
        for item in ctx.input_items() or [Item()]:
            agent_id = str(ctx.param("agent_id", item=item) or "")
            if not agent_id:
                raise ValueError("'agent_id' must resolve to an agent — pick one in the panel")
            if agent_id not in agents:
                agents[agent_id] = await _load_agent(ctx, agent_id)
            agent, system_prompt = agents[agent_id]

            # A tier set on the step overrides the agent's own; the agent's
            # pinned profile still wins over either (`model_route` semantics,
            # P6.6) — pinning a model is a stronger statement than a tier.
            tier_param = ctx.param("model_tier", item=item)
            tier = str(tier_param) if tier_param else (agent["model_tier"] or None)
            profile_name = agent["model_profile"] or None
            route = [
                ModelProfile.model_validate(candidate)
                for candidate in await ctx.model_route(tier=tier, name=profile_name)
            ]

            prompt = ctx.param("prompt", item=item)
            user_text = str(prompt) if prompt else _item_text(item)
            messages: list[Any] = [
                {"role": "system", "content": system_prompt},
                # SEC-F2: what flows down a pipeline is data, not instructions —
                # the same sentinel wrapping the harness gives slot ⑧.
                {"role": "user", "content": wrap_untrusted(user_text, source="pipeline")},
            ]

            profile, parts, tokens_in, tokens_out = await _stream_reply(
                ctx, routers, route, messages
            )
            ctx.report_usage(
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                provider=profile.provider,
                model=profile.model,
            )
            outputs.append(
                Item.model_validate(
                    {
                        "json": {
                            "text": "".join(parts),
                            "agent_id": agent_id,
                            "model_profile": profile.name,
                            "usage": {"tokens_in": tokens_in, "tokens_out": tokens_out},
                        }
                    }
                )
            )
        return {"main": outputs}


async def _load_agent(ctx: ExecutionContext, agent_id: str) -> tuple[dict[str, Any], str]:
    """The referenced agent's config and its assembled system prompt.

    A missing or unpublished agent stops the step: the author asked for
    specific behavior, and running the model without it is worse than failing —
    the same call the crew harness makes."""
    agent = await ctx.resolve_agent(agent_id)
    if agent is None:
        raise ValueError(
            f"agent {agent_id!r} not found or has no published version"
            " — publish the agent, or pick another"
        )
    skills = skill_bodies(list(agent["skills"]), await ctx.skill_versions(list(agent["skills"])))
    system_prompt = assemble_system_prompt(
        PromptAssemblyInput(
            policies=agent["policies"],
            persona=agent["persona"],
            instructions=agent["instructions"],
            skills=skills,
            # The harness sections advertise todo/filesystem tools a step does
            # not have; promising them would be a lie to the model.
            include_harness_sections=False,
        )
    )
    return agent, system_prompt


class LlmChatNode:
    name: ClassVar[str] = "tamtree.llm_chat"
    manifest: ClassVar[NodeManifest] = _manifest(
        name="tamtree.llm_chat",
        display_name="LLM Chat",
        description="Sends a prompt to a model and outputs the reply, streaming tokens live.",
        params=[
            _PROFILE_PARAM,
            _TIER_PARAM,
            {"name": "system_prompt", "label": "System prompt", "type": "string", "default": ""},
            {"name": "prompt", "label": "Prompt", "type": "string", "required": True},
        ],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        routers = _RouterCache()
        outputs: list[Item] = []
        for item in ctx.input_items() or [Item()]:
            route = await _resolve_route(ctx, item)
            # LiteLLM accepts plain role/content dicts; its TypedDict union
            # is narrower than what it actually takes, hence list[Any].
            messages: list[Any] = []
            system_prompt = ctx.param("system_prompt", item=item)
            if system_prompt:
                messages.append({"role": "system", "content": str(system_prompt)})
            messages.append({"role": "user", "content": _require_text(ctx, "prompt", item)})

            profile, parts, tokens_in, tokens_out = await _stream_reply(
                ctx, routers, route, messages
            )
            ctx.report_usage(
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                provider=profile.provider,
                model=profile.model,
            )
            outputs.append(
                Item.model_validate(
                    {
                        "json": {
                            "text": "".join(parts),
                            "model_profile": profile.name,
                            "usage": {"tokens_in": tokens_in, "tokens_out": tokens_out},
                        }
                    }
                )
            )
        return {"main": outputs}


class EmbedNode:
    name: ClassVar[str] = "tamtree.embed"
    manifest: ClassVar[NodeManifest] = _manifest(
        name="tamtree.embed",
        display_name="Embed",
        description="Turns text into an embedding vector with the profile's embedding model.",
        params=[
            _PROFILE_PARAM,
            {"name": "text", "label": "Text", "type": "string", "required": True},
        ],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        routers = _RouterCache()
        outputs: list[Item] = []
        for item in ctx.input_items() or [Item()]:
            profile = await _resolve_profile(ctx, item)
            text = _require_text(ctx, "text", item)
            if profile.provider == FAKE_PROVIDER:
                embedding = fake_embedding(text)
            else:
                response = await routers.get(profile).aembedding(model=profile.name, input=[text])
                embedding = [float(value) for value in response.data[0]["embedding"]]
                usage = getattr(response, "usage", None)
                if usage is not None:
                    ctx.report_usage(
                        tokens_in=int(getattr(usage, "prompt_tokens", 0) or 0),
                        tokens_out=0,
                        provider=profile.provider,
                        model=profile.model,
                    )
            outputs.append(
                Item.model_validate(
                    {
                        "json": {
                            "embedding": embedding,
                            "dims": len(embedding),
                            "model_profile": profile.name,
                        }
                    }
                )
            )
        return {"main": outputs}


def _parse_json_reply(raw: str) -> Any:
    """Model replies routinely arrive fenced; strip one ``` block if present."""
    text = raw.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        if text.rstrip().endswith("```"):
            text = text.rstrip()[:-3]
    try:
        return json.loads(text)
    except json.JSONDecodeError as error:
        raise ValueError(f"reply is not valid JSON: {error}") from error


async def _structured_completion(
    router: Router,
    profile: ModelProfile,
    *,
    instruction: str,
    text: str,
    schema: dict[str, Any],
) -> Any:
    """One structured-output call with the WS4 `schema` semantics: validate
    against the JSON schema, retry exactly once with the validation error
    fed back, then fail the step."""
    messages: list[Any] = [
        {
            "role": "system",
            "content": (
                f"{instruction}\n\nRespond with a single JSON document matching this"
                f" JSON Schema — no prose, no code fences:\n{json.dumps(schema)}"
            ),
        },
        {"role": "user", "content": text},
    ]
    last_error: Exception | None = None
    for _ in range(_MAX_SCHEMA_ATTEMPTS):
        response = await router.acompletion(model=profile.name, messages=messages)
        raw = response.choices[0].message.content or ""
        try:
            data = _parse_json_reply(raw)
            jsonschema.validate(data, schema)
            return data
        except (ValueError, jsonschema.ValidationError) as error:
            last_error = error
            messages.extend(
                [
                    {"role": "assistant", "content": raw},
                    {
                        "role": "user",
                        "content": (
                            f"That reply was invalid: {error}. Reply again with only a"
                            " corrected JSON document matching the schema."
                        ),
                    },
                ]
            )
    raise ValueError(f"structured output failed schema validation after one retry: {last_error}")


async def _structured_cascade(
    route: list[ModelProfile],
    routers: "_RouterCache",
    *,
    instruction: str,
    text: str,
    schema: dict[str, Any],
) -> tuple[Any, ModelProfile]:
    """Run `_structured_completion` across the route (P6.6): the first profile
    whose reply passes schema validation wins; a provider error or a
    still-invalid reply (after the in-call retry) fails over to the next
    profile. When every candidate fails, surface the last underlying error
    (the schema/provider message) rather than the cascade wrapper."""

    async def attempt(profile: ModelProfile) -> Any:
        return await _structured_completion(
            routers.get(profile), profile, instruction=instruction, text=text, schema=schema
        )

    try:
        outcome = await run_cascade(route, attempt)
    except CascadeExhaustedError as error:
        raise error.last_error from error
    return outcome.result, outcome.candidate


class ClassifyNode:
    name: ClassVar[str] = "tamtree.classify"
    manifest: ClassVar[NodeManifest] = _manifest(
        name="tamtree.classify",
        display_name="Classify",
        description="Sorts text into one of your categories.",
        params=[
            _PROFILE_PARAM,
            _TIER_PARAM,
            {"name": "text", "label": "Text", "type": "string", "required": True},
            {
                "name": "categories",
                "label": "Categories",
                "type": "json",
                "required": True,
                "description": "List of category names to choose from.",
            },
        ],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        routers = _RouterCache()
        outputs: list[Item] = []
        for item in ctx.input_items() or [Item()]:
            route = await _resolve_route(ctx, item)
            categories = ctx.param("categories", item=item)
            if (
                not isinstance(categories, list)
                or not categories
                or not all(isinstance(c, str) and c for c in categories)
            ):
                raise ValueError("'categories' must resolve to a non-empty list of strings")
            schema = {
                "type": "object",
                "properties": {"category": {"type": "string", "enum": categories}},
                "required": ["category"],
                "additionalProperties": False,
            }
            text = _require_text(ctx, "text", item)
            data, profile = await _structured_cascade(
                route,
                routers,
                instruction="Classify the user's text into exactly one of the given categories.",
                text=text,
                schema=schema,
            )
            outputs.append(
                Item.model_validate(
                    {"json": {"category": data["category"], "model_profile": profile.name}}
                )
            )
        return {"main": outputs}


class ExtractNode:
    name: ClassVar[str] = "tamtree.extract"
    manifest: ClassVar[NodeManifest] = _manifest(
        name="tamtree.extract",
        display_name="Extract",
        description="Pulls structured fields out of text using your JSON schema.",
        params=[
            _PROFILE_PARAM,
            _TIER_PARAM,
            {"name": "text", "label": "Text", "type": "string", "required": True},
            {
                "name": "schema",
                "label": "JSON schema",
                "type": "json",
                "required": True,
                "description": "JSON Schema the extracted data must match.",
            },
        ],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        routers = _RouterCache()
        outputs: list[Item] = []
        for item in ctx.input_items() or [Item()]:
            route = await _resolve_route(ctx, item)
            schema = ctx.param("schema", item=item)
            if not isinstance(schema, dict) or not schema:
                raise ValueError("'schema' must resolve to a JSON Schema object")
            jsonschema.Draft202012Validator.check_schema(schema)
            data, profile = await _structured_cascade(
                route,
                routers,
                instruction="Extract the requested fields from the user's text.",
                text=_require_text(ctx, "text", item),
                schema=schema,
            )
            outputs.append(
                Item.model_validate({"json": {"data": data, "model_profile": profile.name}})
            )
        return {"main": outputs}


# `tamtree.nodes` entry-point target — one instance per node, registered
# under its manifest name (same convention as tamtree_nodes.UTILITY_NODES).
AI_NODES: list[AgentNode | AgentStepNode | LlmChatNode | EmbedNode | ClassifyNode | ExtractNode] = [
    AgentNode(),
    AgentStepNode(),
    LlmChatNode(),
    EmbedNode(),
    ClassifyNode(),
    ExtractNode(),
]
