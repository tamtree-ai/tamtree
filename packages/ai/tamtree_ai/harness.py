"""§5.1 harness composition — the ONE seam that builds the deepagents
middleware stack from crew config, and the `run_crew_segment` body behind
the engine's `SegmentRunner` dict seam (§6.4).

Adopted (§5.1): todo-list middleware, filesystem middleware over
`ObjectStoreBackend`, summarization middleware, subagent middleware with
crew members as **named** subagents (`delegate_to_agent` = the harness
`task` tool constrained to that list; ad-hoc general-purpose subagents are
off unless the crew opts in), HiL middleware (side-effecting tool
approval) plus a `request_human_input` interrupt tool. Built here: model
access through the `providers.py` adapter only, tool execution through
`ToolRuntime` shims (idempotency key `"{run_id}:{turn}:{tool_call_id}"`),
durability through `TenantCheckpointer` (§10.3 — checkpoint per superstep,
so a retried segment resumes instead of re-spending, §6.4.1).

Nothing outside `packages/ai` imports deepagents/langchain (§20.2 rule 3);
the engine reaches this through `RuntimeContext.crew`. The LangGraph
stream -> §17.4 `RunEvent` adapter lands at P4.6.
"""

import json
from collections.abc import Callable
from typing import Annotated, Any, Protocol, runtime_checkable

from deepagents.middleware import FilesystemMiddleware, SubAgentMiddleware
from deepagents.middleware.patch_tool_calls import PatchToolCallsMiddleware
from deepagents.middleware.subagents import GENERAL_PURPOSE_SUBAGENT, SubAgent
from deepagents.middleware.summarization import create_summarization_middleware
from langchain.agents import create_agent
from langchain.agents.middleware import (
    HumanInTheLoopMiddleware,
    InterruptOnConfig,
    TodoListMiddleware,
)
from langchain.agents.middleware.types import AgentMiddleware
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.tools import BaseTool, InjectedToolCallId, StructuredTool
from langgraph.types import Command, interrupt
from pydantic import BaseModel, Field
from tamtree_sdk import FlowDefinition, PluginRegistry
from tamtree_sdk.tools import ToolLimits, ToolRuntime, ToolSpec

from tamtree_ai.events import (
    CrewEventEmitter,
    EventSink,
    map_stream_chunk,
    reset_token_sink,
    set_token_sink,
)
from tamtree_ai.fsbackend import ObjectStoreBackend, crew_fs_key
from tamtree_ai.models import ModelProfile
from tamtree_ai.prompt import ContextBudgeter, PromptAssemblyInput, assemble_system_prompt
from tamtree_ai.providers import get_chat_model
from tamtree_ai.skillmd import parse_skill_markdown

__all__ = [
    "CrewConfig",
    "CrewSegmentRunner",
    "MemberConfig",
    "crew_config_from_flow",
    "request_human_input",
    "run_pipeline",
    "runtime_tool",
]

_AI_ROOT_KIND = "ai_root"

# Duplicated object-store key shapes (the engine's stores.py owns the
# originals; §20.2 rule 1 makes engine and ai siblings, so the *format* is
# the contract, not the function).
_DRAFT_DEFINITION_KEY = "ws/{workspace_id}/runs/{run_id}/definition.json"
_TRIGGER_INPUT_KEY = "ws/{workspace_id}/runs/{run_id}/trigger.json"


# -- seams (structural twins of the engine protocols) -----------------------


@runtime_checkable
class ObjectStore(Protocol):
    async def put_json(self, key: str, value: Any) -> None: ...

    async def get_json(self, key: str) -> Any | None: ...


@runtime_checkable
class FlowSource(Protocol):
    async def load(self, workspace_id: str, flow_id: str, flow_version: int) -> FlowDefinition: ...


@runtime_checkable
class ProfileSource(Protocol):
    async def resolve_profile(
        self, workspace_id: str, name: str | None = None
    ) -> dict[str, Any] | None: ...

    async def resolve_pricing(self, provider: str, model: str) -> dict[str, Any] | None:
        """P4.9: `{"input_per_1k": Decimal, "output_per_1k": Decimal}` from
        the price book — None leaves segment cost at 0."""
        ...


@runtime_checkable
class SkillStore(Protocol):
    """Resolves pinned `skill_version_id`s to their stored versions (P4.8).
    Each dict carries `id`, `name`, `content_md`, `scan_status`."""

    async def resolve_skills(
        self, workspace_id: str, skill_version_ids: list[str]
    ) -> list[dict[str, Any]]: ...


@runtime_checkable
class AgentSource(Protocol):
    """Resolves a standalone agent's active version into a `CrewConfig`-shaped
    dict (P-AGENTS): `instructions`, `model_profile` (name), `persona`
    (content_md), `policies` (list[content_md]), `allow_general_subagents`,
    `tools` (ToolSpec-shaped dicts), `skills` (skill_version_ids in attach
    order). `members` is not included — crew composition stays per-flow.
    Returns None if the agent or its active version is gone."""

    async def resolve_agent(self, workspace_id: str, agent_id: str) -> dict[str, Any] | None: ...


@runtime_checkable
class ThreadStore(Protocol):
    """What the runner needs from `TenantCheckpointer` (§10.3): the saver
    for graph compilation and tenant-derived thread configs."""

    @property
    def saver(self) -> Any: ...

    def config_for(self, workspace_id: str, conversation_id: str) -> dict[str, Any]: ...


# -- crew config -------------------------------------------------------------


class MemberConfig(BaseModel):
    """One named crew member -> one named subagent (§5.1)."""

    name: str
    description: str = ""
    instructions: str = ""
    model_profile: str | None = None


class CrewConfig(BaseModel):
    """Harness-shaped crew config from the Agent root node's params (the
    loop-control knobs stay engine-side in `CrewSpec`)."""

    instructions: str = "You are the lead agent of this crew."
    model_profile: str | None = None  # None = workspace default
    members: list[MemberConfig] = Field(default_factory=list)
    # §5.1: ad-hoc general-purpose subagents are off by default.
    allow_general_subagents: bool = False
    tools: list[ToolSpec] = Field(default_factory=list)
    # P4.7 prompt assembly slots ①② (full DB attach lands with agents tables).
    persona: str = ""
    policies: list[str] = Field(default_factory=list)
    # P4.8 slot ④: pinned `skill_version_id`s in attachment order, resolved
    # through the `SkillStore` seam at graph build (D6).
    skills: list[str] = Field(default_factory=list)
    context_budgeter: ContextBudgeter | None = None


async def crew_config_from_flow(
    definition: FlowDefinition,
    registry: PluginRegistry,
    *,
    agents: "AgentSource | None" = None,
    workspace_id: str | None = None,
) -> CrewConfig:
    """The crew's Agent root node (manifest kind `ai_root`) supplies the harness
    config — same discovery rule as the engine's `load_crew`. When the node sets
    `agent_id`, the config is loaded from that standalone agent through the
    `AgentSource` seam (P-AGENTS); `members` still comes from the node, because
    crew composition is per-flow (decision 1). Otherwise the node's own params
    carry the config (legacy inline path)."""
    manifests = {name: impl.manifest for name, impl in registry.nodes().items()}
    for node in definition.nodes:
        manifest = manifests.get(node.type)
        if manifest is None or manifest.kind != _AI_ROOT_KIND:
            continue
        agent_id = node.params.get("agent_id")
        if agent_id:
            if agents is None or workspace_id is None:
                raise ValueError("crew references an agent but no AgentSource is wired")
            resolved = await agents.resolve_agent(workspace_id, str(agent_id))
            if resolved is None:
                raise ValueError(f"agent {agent_id!r} not found (or has no published version)")
            data = dict(resolved)
            data["members"] = node.params.get("members", [])  # per-flow (decision 1)
            return _crew_config(data)
        return _crew_config(node.params)
    raise ValueError("crew flow has no Agent root node")


def _crew_config(source: dict[str, Any]) -> CrewConfig:
    """Build a `CrewConfig` from a field source, dropping blanks so model
    defaults apply (shared by the agent-reference and inline paths)."""
    return CrewConfig.model_validate(
        {k: v for k, v in source.items() if k in CrewConfig.model_fields and v not in (None, "")}
    )


# -- HiL + tool shims ---------------------------------------------------------


def request_human_input(question: str) -> str:
    """Ask the human operator a question and wait for their reply. Use this
    when you are missing information only a human can provide."""
    reply = interrupt({"kind": "input", "prompt": question})
    return str(reply)


def _human_input_tool() -> BaseTool:
    return StructuredTool.from_function(
        func=request_human_input,
        name="request_human_input",
        description=request_human_input.__doc__ or "",
    )


def run_pipeline(flow_id: str, input: dict[str, Any] | None = None) -> str:
    """Run a saved pipeline flow as a tool and return its result (P4.10c
    pipeline-as-tool). Hand a deterministic sub-procedure — an ETL, a lookup,
    a fixed transform — to a pipeline instead of doing it step by step
    yourself. `flow_id` is the pipeline to run; `input` is passed to its
    trigger. The engine runs the pipeline as a child of this run and resumes
    you with its output."""
    result = interrupt({"kind": "pipeline_call", "flow_id": flow_id, "input": input})
    return json.dumps(result)


def _run_pipeline_tool() -> BaseTool:
    return StructuredTool.from_function(
        func=run_pipeline,
        name="run_pipeline",
        description=run_pipeline.__doc__ or "",
    )


class _TurnClock:
    """Shared mutable turn counter: the segment loop advances it, tool
    shims read it for the §17.6 idempotency key."""

    def __init__(self, start: int = 0) -> None:
        self.turn = start


def runtime_tool(
    spec: ToolSpec,
    runtime: ToolRuntime,
    *,
    run_id: str,
    workspace_id: str,
    clock: _TurnClock,
    description: str = "",
    limits: ToolLimits | None = None,
) -> BaseTool:
    """A langchain tool that executes through the `ToolRuntime` (§17.6) —
    never directly. The idempotency key `"{run_id}:{turn}:{tool_call_id}"`
    makes replays after activity retries collapse to one execution (C5)."""

    async def _execute(
        input: dict[str, Any],
        tool_call_id: Annotated[str, InjectedToolCallId],
    ) -> str:
        result = await runtime.execute(
            spec,
            input,
            workspace_id=workspace_id,
            idempotency_key=f"{run_id}:{clock.turn}:{tool_call_id}",
            limits=limits or ToolLimits(),
        )
        if not result.ok:
            return json.dumps({"error": result.error})
        return json.dumps({"output": result.output, "deduplicated": result.deduplicated})

    return StructuredTool.from_function(
        coroutine=_execute,
        name=spec.id,
        description=description or f"Execute the {spec.id} tool.",
    )


# -- segment payloads (dict twins of the engine models) -----------------------


class _SegmentRun(BaseModel):
    run_id: str
    flow_id: str
    flow_version: int
    workspace_id: str
    conversation_id: str
    untrusted_channel: bool = False  # SEC-F3 (§6.8)
    start_turns: int = 0
    resume_value: str | dict[str, Any] | None = None


class _SegmentInput(BaseModel):
    run: _SegmentRun
    thread_id: str
    # A plain reply for `input` interrupts; a decision dict
    # ({"decision", "message"?, "args"?}) for `approval` gates (§6.8).
    resume_value: str | dict[str, Any] | None = None
    turn_budget: int
    segment_seq: int = 0  # deterministic usage-step key (P4.9)


# -- the runner ---------------------------------------------------------------


class CrewSegmentRunner:
    """`RuntimeContext.crew` implementation: one call = one §6.4 segment on
    the deepagents harness, checkpointed per superstep under the
    tenant-derived thread key."""

    def __init__(
        self,
        *,
        registry: PluginRegistry,
        flows: FlowSource,
        models: ProfileSource,
        object_store: ObjectStore,
        threads: ThreadStore,
        tool_runtime: ToolRuntime | None = None,
        model_factory: Callable[[dict[str, Any]], BaseChatModel] | None = None,
        events: EventSink | None = None,
        skills: SkillStore | None = None,
        agents: AgentSource | None = None,
    ) -> None:
        self._registry = registry
        self._flows = flows
        self._models = models
        self._store = object_store
        self._threads = threads
        self._tool_runtime = tool_runtime
        self._events = events
        self._skills = skills
        self._agents = agents
        self._model_factory = model_factory or (
            lambda profile: get_chat_model(ModelProfile.model_validate(profile))
        )

    async def _definition(self, run: _SegmentRun) -> FlowDefinition:
        if run.flow_version == 0:
            data = await self._store.get_json(
                _DRAFT_DEFINITION_KEY.format(workspace_id=run.workspace_id, run_id=run.run_id)
            )
            if data is None:
                raise ValueError(f"draft run {run.run_id} has no definition snapshot")
            return FlowDefinition.model_validate(data)
        return await self._flows.load(run.workspace_id, run.flow_id, run.flow_version)

    async def _skill_bodies(self, workspace_id: str, config: CrewConfig) -> list[str]:
        """Resolve pinned skill versions to slot-④ bodies, attachment order
        preserved (WS3/D6). Non-clean content never reaches the prompt: the
        CRUD layer already rejects attaching it (409), so a non-clean row
        here means the scan flipped after pinning — fail the segment loudly
        instead of injecting the content."""
        if not config.skills:
            return []
        if self._skills is None:
            raise ValueError("crew has skills attached but no SkillStore is wired")
        versions = await self._skills.resolve_skills(workspace_id, list(config.skills))
        by_id = {str(version["id"]): version for version in versions}
        bodies: list[str] = []
        for version_id in config.skills:
            version = by_id.get(version_id)
            if version is None:
                raise ValueError(f"skill version {version_id!r} not found")
            if version.get("scan_status") != "clean":
                name = str(version.get("name") or version_id)
                status = str(version.get("scan_status"))
                raise ValueError(
                    f"skill {name!r} is {status}, not clean — refusing to attach (WS3)"
                )
            bodies.append(parse_skill_markdown(str(version["content_md"])).body)
        return bodies

    async def _model_for(self, workspace_id: str, profile_name: str | None) -> BaseChatModel:
        profile = await self._models.resolve_profile(workspace_id, profile_name)
        if profile is None:
            raise ValueError(f"no model profile {profile_name!r} (or workspace default)")
        return self._model_factory(profile)

    def _tools(self, config: CrewConfig, run: _SegmentRun, clock: _TurnClock) -> list[BaseTool]:
        # Every crew can ask a human (§6.8) and delegate a deterministic
        # sub-procedure to a pipeline (P4.10c); both park the segment via an
        # interrupt the workflow drives.
        tools: list[BaseTool] = [_human_input_tool(), _run_pipeline_tool()]
        for spec in config.tools:
            if self._tool_runtime is None:
                raise ValueError("crew has tools attached but no ToolRuntime is wired")
            tools.append(
                runtime_tool(
                    spec,
                    self._tool_runtime,
                    run_id=run.run_id,
                    workspace_id=run.workspace_id,
                    clock=clock,
                )
            )
        return tools

    async def _build_graph(
        self,
        config: CrewConfig,
        run: _SegmentRun,
        backend: ObjectStoreBackend,
        clock: _TurnClock,
    ) -> Any:
        lead_model = await self._model_for(run.workspace_id, config.model_profile)
        middleware: list[AgentMiddleware[Any, Any, Any]] = [
            TodoListMiddleware(),
            FilesystemMiddleware(backend=backend),
        ]
        subagents: list[SubAgent] = []
        for member in config.members:
            member_model = (
                await self._model_for(run.workspace_id, member.model_profile)
                if member.model_profile
                else lead_model
            )
            subagents.append(
                SubAgent(
                    name=member.name,
                    description=member.description or f"Crew member {member.name}.",
                    system_prompt=member.instructions or f"You are {member.name}.",
                    model=member_model,
                    tools=[],
                )
            )
        if config.allow_general_subagents:  # per-crew opt-in (§5.1)
            subagents.append(
                SubAgent({**GENERAL_PURPOSE_SUBAGENT, "model": lead_model, "tools": []})
            )
        if subagents:
            middleware.append(SubAgentMiddleware(backend=backend, subagents=subagents))
        middleware.extend(
            [
                create_summarization_middleware(
                    lead_model,
                    backend,
                    trim_tokens_to_summarize=(
                        config.context_budgeter.threshold_tokens
                        if config.context_budgeter is not None
                        else None
                    ),
                ),
                PatchToolCallsMiddleware(),  # dangling tool-call repair (§5.1)
            ]
        )
        # SEC-F3 (§6.8): the approval gate applies to untrusted-channel runs
        # only — editor test-runs and API-key runs execute directly; the
        # per-attachment `allow_autonomous` flag opts a single tool out.
        if run.untrusted_channel:
            side_effecting: dict[str, bool | InterruptOnConfig] = {
                spec.id: True
                for spec in config.tools
                if spec.side_effecting and not spec.allow_autonomous
            }
            if side_effecting:
                middleware.append(HumanInTheLoopMiddleware(interrupt_on=side_effecting))
        system_prompt = assemble_system_prompt(
            PromptAssemblyInput(
                policies=config.policies,
                persona=config.persona,
                instructions=config.instructions,
                skills=await self._skill_bodies(run.workspace_id, config),
            )
        )
        return create_agent(
            model=lead_model,
            tools=self._tools(config, run, clock),
            system_prompt=system_prompt,
            middleware=middleware,
            checkpointer=self._threads.saver,
        )

    async def _initial_message(self, run: _SegmentRun) -> str:
        doc = await self._store.get_json(
            _TRIGGER_INPUT_KEY.format(workspace_id=run.workspace_id, run_id=run.run_id)
        )
        if isinstance(doc, dict):
            for items in doc.values():
                for item in items if isinstance(items, list) else []:
                    payload = item.get("json") if isinstance(item, dict) else None
                    if isinstance(payload, dict):
                        for key in ("message", "text", "prompt"):
                            if isinstance(payload.get(key), str) and payload[key]:
                                return str(payload[key])
                        return json.dumps(payload)
        return "Begin the task."

    @staticmethod
    def _pending_interrupt(state: Any) -> Any | None:
        for task in getattr(state, "tasks", ()) or ():
            interrupts = getattr(task, "interrupts", ()) or ()
            if interrupts:
                return interrupts[0]
        return None

    @staticmethod
    def _pipeline_call_view(pending: Any) -> dict[str, Any] | None:
        """The `run_pipeline` interrupt payload ({"flow_id", "input"}) when
        the pending interrupt is a pipeline-as-tool call (P4.10c) — None for
        every other interrupt kind."""
        value = getattr(pending, "value", None)
        if isinstance(value, dict) and value.get("kind") == "pipeline_call":
            return {"flow_id": value.get("flow_id"), "input": value.get("input")}
        return None

    @staticmethod
    def _interrupt_view(pending: Any) -> tuple[str, str, dict[str, Any] | None]:
        """(human_kind, prompt, pending_tool) for a pending interrupt
        (§6.8): the HiL middleware's HITLRequest is an `approval`; the
        `request_human_input` tool (and anything else) is an `input`."""
        value = getattr(pending, "value", None)
        if isinstance(value, dict) and value.get("action_requests"):
            request = value["action_requests"][0]
            name = str(request.get("name", "tool"))
            args = dict(request.get("args", {}))
            prompt = str(request.get("description") or f"Approve running {name}?")
            return "approval", prompt, {"name": name, "args": args}
        question = value.get("prompt") if isinstance(value, dict) else None
        return "input", str(question or "Waiting for you."), None

    @classmethod
    def _resume_command(cls, pending: Any, value: str | dict[str, Any] | None) -> Command[Any]:
        """Map the seam's resume value onto what the interrupt expects
        (§6.8). A pipeline-as-tool call resumes with the child's result dict
        verbatim (P4.10c). `input` interrupts take the reply text. `approval`
        gates take a HITLResponse decision list — one decision applied to
        every gated call of the turn; anything that is not an explicit
        decision (plain text, a timeout default) REJECTS: the gate never
        auto-approves (SEC-F3)."""
        if cls._pipeline_call_view(pending) is not None:
            return Command(resume=value if value is not None else {})
        kind, _, tool = cls._interrupt_view(pending)
        if kind != "approval":
            if isinstance(value, dict):
                value = str(value.get("message", ""))
            return Command(resume=value if value is not None else "")
        requests = getattr(pending, "value", {}).get("action_requests", [])
        decision_value = value.get("decision") if isinstance(value, dict) else None
        message = value.get("message", "") if isinstance(value, dict) else str(value or "")
        decision: dict[str, Any]
        if decision_value == "approve":
            decision = {"type": "approve"}
        elif decision_value == "edit":
            args = value.get("args") if isinstance(value, dict) else None
            edited = dict(args) if isinstance(args, dict) else (tool or {}).get("args", {})
            decision = {
                "type": "edit",
                "edited_action": {"name": (tool or {}).get("name", ""), "args": edited},
            }
        elif decision_value == "respond":
            decision = {"type": "respond", "message": message}
        else:  # reject — explicit, or any non-decision input
            decision = {"type": "reject"}
            if message:
                decision["message"] = message
        return Command(resume={"decisions": [dict(decision) for _ in requests]})

    async def run_segment(
        self, segment: dict[str, Any], *, heartbeat: Callable[[], None]
    ) -> dict[str, Any]:
        seg = _SegmentInput.model_validate(segment)
        run = seg.run
        definition = await self._definition(run)
        config = await crew_config_from_flow(
            definition, self._registry, agents=self._agents, workspace_id=run.workspace_id
        )

        fs_key = crew_fs_key(run.workspace_id, run.run_id)
        backend = ObjectStoreBackend(await self._store.get_json(fs_key) or {})
        clock = _TurnClock(run.start_turns)
        graph = await self._build_graph(config, run, backend, clock)
        thread_cfg = self._threads.config_for(run.workspace_id, seg.thread_id)

        state = await graph.aget_state(thread_cfg)
        pending = self._pending_interrupt(state)
        has_checkpoint = bool(getattr(state, "values", None))
        input_: Any
        if pending is not None:
            # Resume = `Command(resume=value)` against the same thread (§6.4);
            # timeout defaults arrive here exactly like a human reply.
            input_ = self._resume_command(pending, seg.resume_value)
        elif not has_checkpoint:
            opener = seg.resume_value if isinstance(seg.resume_value, str) else None
            input_ = {
                "messages": [
                    {
                        "role": "user",
                        "content": opener or await self._initial_message(run),
                    }
                ]
            }
        elif seg.resume_value is not None:
            content = (
                seg.resume_value
                if isinstance(seg.resume_value, str)
                else str(seg.resume_value.get("message", ""))
            )
            input_ = {"messages": [{"role": "user", "content": content}]}
        else:
            input_ = None  # continue from the last checkpoint (turn-budget rollover)

        turns_used = 0
        delegations: list[str] = []
        interrupted = False
        # P4.9: everything in the segment prices at the lead profile's rate.
        lead_profile = await self._models.resolve_profile(run.workspace_id, config.model_profile)
        rates = None
        if lead_profile is not None:
            rates = await self._models.resolve_pricing(
                str(lead_profile["provider"]), str(lead_profile["model"])
            )
        emitter = CrewEventEmitter(run_id=run.run_id, sink=self._events, rates=rates)
        pending_interrupt: tuple[str, str, dict[str, Any] | None] | None = None

        async def _emit_interrupt() -> None:
            nonlocal pending_interrupt
            state_now = await graph.aget_state(thread_cfg)
            pending = self._pending_interrupt(state_now)
            if pending is None or self._pipeline_call_view(pending) is not None:
                # A pipeline-as-tool call is not a human wait — no
                # awaiting_human event; the workflow drives it (P4.10c).
                return
            pending_interrupt = self._interrupt_view(pending)
            human_kind, prompt, pending_tool = pending_interrupt
            await emitter.on_awaiting_human(kind=human_kind, prompt=prompt, payload=pending_tool)

        stream = graph.astream(input_, config=thread_cfg, stream_mode="updates")
        token_token = set_token_sink(emitter.on_token_delta)
        try:
            async for update in stream:
                heartbeat()  # per superstep (§6.5)
                if await map_stream_chunk(emitter, update, on_interrupt=_emit_interrupt):
                    interrupted = True
                    break
                for payload in update.values():
                    messages = payload.get("messages") if isinstance(payload, dict) else None
                    for message in messages or []:
                        if isinstance(message, AIMessage):
                            turns_used += 1  # one lead model call = one turn
                            clock.turn += 1
                            for call in message.tool_calls:
                                if call.get("name") == "task":
                                    member = str(
                                        call.get("args", {}).get("subagent_type", "unknown")
                                    )
                                    delegations.append(member)
                if backend.dirty:
                    await self._store.put_json(fs_key, backend.files)
                    backend.dirty = False
                if turns_used >= seg.turn_budget:
                    break
        finally:
            reset_token_sink(token_token)
            # Breaking at the budget must not leave the run loop (and its
            # pending checkpoint write) dangling on the saver connection.
            await stream.aclose()

        if backend.dirty:
            await self._store.put_json(fs_key, backend.files)
            backend.dirty = False

        state = await graph.aget_state(thread_cfg)
        pending = self._pending_interrupt(state)
        result: dict[str, Any] = {"turns_used": turns_used}
        pipeline_call = self._pipeline_call_view(pending) if pending is not None else None
        if pipeline_call is not None:
            # P4.10c: parked on a `run_pipeline` call — the workflow runs the
            # child pipeline and resumes this segment with its result.
            result |= {"kind": "pipeline_call", "pipeline_call": pipeline_call}
        elif pending is not None or interrupted:
            if pending_interrupt is not None:
                human_kind, prompt, pending_tool = pending_interrupt
            elif pending is not None:
                human_kind, prompt, pending_tool = self._interrupt_view(pending)
                await emitter.on_awaiting_human(
                    kind=human_kind, prompt=prompt, payload=pending_tool
                )
            else:
                human_kind, prompt, pending_tool = "input", "Waiting for you.", None
            result |= {
                "kind": "awaiting_human",
                "prompt": prompt,
                "human_kind": human_kind,
                "pending_tool": pending_tool,
            }
        elif getattr(state, "next", ()):
            result |= {"kind": "turn_budget"}
        else:
            answer = next(
                (
                    str(message.content)
                    for message in reversed(state.values.get("messages", []))
                    if isinstance(message, AIMessage) and message.content
                ),
                "",
            )
            result |= {"kind": "final_answer", "answer": answer}
        result["steps"] = [
            {
                "run_id": run.run_id,
                "workspace_id": run.workspace_id,
                "node_id": f"delegate:{run.start_turns + index}:{member}",
                "node_type": "crew.delegate",
                "step_index": run.start_turns + index,
                "status": "succeeded",
            }
            for index, member in enumerate(delegations)
        ]
        if emitter.tokens_in or emitter.tokens_out:
            # P4.9: the segment's spend as one usage step — keyed by the
            # workflow's deterministic `segment_seq` so at-least-once retries
            # upsert (and ledger) exactly once per segment.
            result["steps"].append(
                {
                    "run_id": run.run_id,
                    "workspace_id": run.workspace_id,
                    "node_id": f"crew-usage:{seg.segment_seq}",
                    "node_type": "crew.usage",
                    "step_index": seg.segment_seq,
                    "status": "succeeded",
                    "tokens_in": emitter.tokens_in,
                    "tokens_out": emitter.tokens_out,
                    "cost_usd": str(emitter.cost_usd),
                    "provider": str(lead_profile["provider"]) if lead_profile else "",
                    "model": str(lead_profile["model"]) if lead_profile else "",
                }
            )
        return result
