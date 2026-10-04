# `packages/ai` (`tamtree_ai`)

The optional LLM/agent layer: LiteLLM model routing, the deepagents-based crew
harness (multi-turn agent sessions on LangGraph with Postgres checkpointing),
skills, personas, memory, RAG embeddings, the MCP client, and the workflow
Composer's LLM-driven flow editor. Kept out of `packages/engine`/
`packages/server`'s hard dependency graph deliberately, so a kernel-only boot
(pipelines with no LLM nodes) never has to import langchain/langgraph/
litellm. 26 source files, 8,607 lines.

## What's here

- `harness.py` — §5.1: builds the deepagents middleware stack (todo-list,
  filesystem-over-`ObjectStoreBackend`, summarization, subagent/
  `delegate_to_agent`, HiL approval middleware) and `run_crew_segment`. The
  densest single explanation of how agent execution actually works — read
  its module docstring first.
- `nodes.py` — `AI_NODES`: `AgentNode`/`AgentStepNode`, `ClassifyNode`,
  `EmbedNode`, `ExtractNode` — single-call LLM nodes routed through
  `run_agent_step`.
- `worker.py` — `LazyCrewSegmentRunner`/`LazyComposerRunner`, resolved
  dynamically by the server so a static import doesn't drag langgraph into
  `tamtree_server` (§20.2).
- `providers.py` — the langchain model adapter, used only by the crew
  harness.
- `models.py` — `ModelProfile`, `build_router` (LiteLLM `Router`).
- `checkpointer.py` — `TenantCheckpointer`, Postgres-backed LangGraph thread
  state (the `threads` schema carve-out — see
  [docs/contributing/deep-dives/data-model.md](../../docs/contributing/deep-dives/data-model.md)).
- `composer.py`/`composer_runner.py`/`composer_prompt.py` — the flow-editing
  agent.
- `cascade.py` — model-fallback cascade.
- `skillmd.py`/`skillscan.py` — Markdown skill parsing/scanning.
- `mcp_client.py`/`mcp_sync.py` — MCP server registration and tool sync.
- `pricing.py`, `embeddings.py`, `prompt.py`, `guardrail_middleware.py`.

## Contracts

`AI_NODES` via the `tamtree.nodes` entry point (`ai =
"tamtree_ai.nodes:AI_NODES"`). `build_crew_runner`/`build_composer_runner` in
`worker.py` are what `packages/server` dynamically imports rather than
statically depends on.

## Depends on / depended on by

Depends on `tamtree-kernel` and `tamtree-nodes` (for the shared node/tool
contract). Depended on by ~20 modules in `packages/server` (`models_api.py`,
`tools_api.py`, `memories_api.py`, `guardrails_api.py`, `skills_api.py`,
`modelresolver.py`, `tool_runtime_wiring.py`, `widget_runtime.py`, …) and by
`packages/testkit`.

## Known limitation

Crew-member (subagent) failures propagate and fail the whole segment rather
than returning a structured tool error to the lead — deepagents doesn't
isolate member crashes. Per-member LLM spend isn't separately metered either;
only the lead segment's spend is (the `crew.usage` step).

## Start here

`harness.py`'s module docstring, then `nodes.py` for the node-level entry
points.
