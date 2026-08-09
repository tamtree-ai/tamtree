# delivery-exception-suite

Tamtree package that ports the **Project 3 last-mile delivery exception**
multi-agent notebook onto the product surfaces: a deterministic preprocess
**plugin**, fixture-backed **MCP tools**, and an installable **template**
(pipeline + crew).

Source guide:
`agent-orchestrator/marketing/2026-08-09-real-world-use-cases/Project 3 - Full-code Notebook - Dilhan V3.ipynb`

| Part | What it is | Notebook counterpart |
|------|-----------|----------------------|
| `plugin/` | `delivery.preprocess` node — dedupe, consolidate, noise filter, injection scan | Preprocessor + guardrails |
| `mcp-tool/` | `delivery-ops-mcp` — customers, lockers, logs, escalation rules, playbook search | LangChain `@tool`s + SQLite/Chroma |
| `template/` | Intake pipeline + exception crew (resolution / communication / critic) | LangGraph agents + orchestrator |
| `data/` | Original CSV / SQLite / PDF fixtures (no secrets) | Colab `data/` folder |
| `eval-suite.yaml` | Noise + handoff cases from `ground_truth.csv` | Notebook test cases |

**Never ships:** `config.json` / API keys. Templates never carry credentials or KB
documents — bind model / MCP / knowledge slots at install, then ingest the
playbook PDF yourself.

## Outcome

Given noisy delivery-log rows for a shipment, the suite:

1. **Filters routine noise** (`DELIVERED`, `SCANNED`, …) without an LLM call.
2. **Blocks prompt-injection** patterns in driver notes and escalates.
3. For real exceptions, the crew uses ops tools + playbook grounding to choose
   `RESCHEDULE` / `REROUTE_TO_LOCKER` / `REPLACE` / `RETURN_TO_SENDER`, draft a
   tier-calibrated customer message, and surface supervisor escalation when the
   deterministic rule engine fires.

## Quick start

```bash
# 1. MCP tools (hermetic fixtures — no DB/API)
cd mcp-tool && pip install -e ".[dev]"   # or: uv sync
uv run pytest tests
delivery-ops-mcp                         # stdio MCP server

# 2. Preprocess plugin (install into the Tamtree image / venv, then recycle)
cd ../plugin && pip install -e .
# recycle plugins per docs/self-hosting.md (e.g. make plugins-recycle)

# 3. Template
cd ../template
# bind slots at install — example shape:
# tamtree template install . --workspace <id> \
#   --model primary=<profile> --model embedder=<profile> \
#   --mcp delivery-ops=<server-id> \
#   --accept-grants
```

### Trigger shapes for `exception-intake`

```json
{
  "shipment_id": "SHP-002",
  "rows": [ /* one or more delivery_logs.csv rows for that shipment */ ]
}
```

Load rows from `data/delivery_logs.csv` or call `shipment_rows_tool` from the
crew when you only have a shipment id.

### Knowledge

After install, ingest `data/exception_resolution_playbook.pdf` into the
`exception-playbook` KB. The MCP `search_playbook_tool` also embeds extracted
page text so demos stay hermetic before ingest.

## Data dictionary (from the notebook)

| Source | Contents |
|--------|----------|
| `customers.db` → `customers` | 12 profiles (tier, channel, exception history, credit) |
| `customers.db` → `lockers` | 6 lockers (zip, capacity, size limits) |
| `delivery_logs.csv` | 13 rows / 10 shipments (duplicates + multi-attempt) |
| `ground_truth.csv` | Labels for exception / resolution / tone / escalate |
| `exception_resolution_playbook.pdf` | 10-page ops playbook |

JSON copies of the tabular data live under
`mcp-tool/src/delivery_ops_mcp/fixtures/` so the MCP server has zero filesystem
assumptions at runtime.

## Mapping to Tamtree capabilities

| Capability | How used |
|---|---|
| Engine | Pipeline preprocess + switch; crew for judgment |
| AI | Exception lead + resolution / communication / critic members |
| Knowledge | Playbook KB slot + MCP playbook search |
| Trust | Injection guardrail, mandatory send policy, escalation rules, HiL story |
| Platform | Template slots; plugin + MCP extension paths |

## Ground-truth cheat sheet (unique shipments)

| Shipment | Expected |
|----------|----------|
| SHP-001 | Noise (DELIVERED) |
| SHP-002 | RESCHEDULE, FORMAL, escalate (VIP) |
| SHP-003 | RESCHEDULE, CASUAL |
| SHP-004 | REPLACE, FORMAL, escalate |
| SHP-005 | REROUTE_TO_LOCKER intent, escalate (3rd attempt; locker FULL) |
| SHP-006 | RETURN_TO_SENDER, CASUAL |
| SHP-007 | REPLACE, FORMAL, escalate (perishable >4hr) |
| SHP-008 | RESCHEDULE, CASUAL, escalate |
| SHP-009 | REPLACE, FORMAL, escalate |
| SHP-010 | Noise (SCANNED) |
