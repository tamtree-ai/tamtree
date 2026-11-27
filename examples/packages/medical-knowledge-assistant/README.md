# medical-knowledge-assistant

A **template package**: a RAG clinical-reference assistant grounded in the
Merck Manual, ported from the `MLS_Week_2_Medical_Assistant.ipynb` notebook
(`changes/2026-08-08-regression-test/run-06-ai-medical-assistant/` in the
planning repo) onto Tamtree's Agent + KnowledgeBase + Policy primitives.

## Why this shape

The notebook is **not** a multi-agent/LangGraph pipeline — it's a single
system prompt (`qna_system_message`) plus a Chroma retriever
(`chunk_size=256`, `chunk_overlap=20` tokens, `k=3`) built once and queried
per question. That is exactly one Tamtree **Agent** with one **KnowledgeBase**
attached — no custom node, no MCP tool, no plugin. Everything the notebook's
Python does (embed, chunk, retrieve, prompt-template, refuse when ungrounded)
is a config value or a native capability here, which is why this package
ships **zero code**.

| Notebook | This package |
|---|---|
| `system_prompt` / `qna_system_message` | `template/personas/clinical-voice.yaml` (voice) + `template/agents/clinical-desk.yaml` (task instructions) |
| "Sorry, this is out of my knowledge base." refusal rule | `template/policies/clinical-grounding.yaml` — **mandatory** enforcement, not just a prompt suggestion |
| `RecursiveCharacterTextSplitter(chunk_size=256, chunk_overlap=20)` + `Chroma.from_documents(...)` | `template/knowledge/merck-manual.yaml` (`chunk_target_tokens: 256`, `chunk_overlap_pct: 8`) — config only, no documents (§17.9) |
| `vectorstore.as_retriever(search_kwargs={"k": 3})` | `retriever_top_k: 3` on the same KB |
| `generate_rag_response(...)` chat loop | `template/flows/clinical-desk-crew.yaml` — a crew flow (Agent root), talked to via chat rather than triggered |

## Package contents

| Path | What it is |
|---|---|
| `README.md` | This file — why this shape, findings, known platform issues |
| `how-to.md` | Condensed step-by-step command reference — start here if you just want to run it |
| `template/template.yaml` | The manifest: `requires` (model + knowledge slots) + resource list |
| `template/personas/clinical-voice.yaml` | Voice, separate from task instructions |
| `template/policies/clinical-grounding.yaml` | The mandatory grounding/refusal rule |
| `template/knowledge/merck-manual.yaml` | KB config — ships empty, no documents (§17.9) |
| `template/agents/clinical-desk.yaml` | The agent — ties persona, policy, KB together, bound to the `primary` model slot; confirms scope with `request_human_input(choices=...)` before answering an ambiguous question (see "Scope confirmation" below) |
| `template/flows/clinical-desk-crew.yaml` | The crew flow (Agent root) you talk to |
| `scripts/ingest-manual.sh` | Uploads a Merck Manual PDF you have the rights to into the KB |
| `demo/medical-desk.html`, `demo/widget.js`, `demo/serve.sh` | The demo storefront page + widget bundle + local server |
| `demo/test-cases.md` | The notebook's 4 demo questions + refusal case + a scope-confirmation case, expected outcomes, and what this package's own verification pass observed |

## Install it yourself

### 0. Prerequisites

A running dev loop (`make infra`, `uv run tamtree db upgrade`, `make dev`) and
**both Temporal workers** — the runs-namespace worker executes the crew chat,
the `tamtree-system` worker executes `KbIngestWorkflow` (KB ingestion):

```bash
cd tamtree    # your clone of this repository
make worker   # runs + tamtree-system, foreground; Ctrl-C stops both
```

You need two model profiles in the target workspace before installing:

- a **chat** profile (`OpenRouter gpt-4o-mini` is already seeded in the dev
  workspace and marked default — nothing to do)
- an **embeddings** profile. This package was built against a **local
  Ollama** embedder, so RAG retrieval is real (not the `fake` provider) with
  no API key:

  ```bash
  ollama pull nomic-embed-text
  ```

  Then create the profile (Studio → Models, or `POST /api/models`):

  ```json
  {
    "name": "Ollama nomic-embed-text",
    "provider": "ollama",
    "model": "nomic-embed-text",
    "modality": "embedding",
    "params": {"base_url": "http://localhost:11434"},
    "is_default": true
  }
  ```

  **Don't mark it `is_default: true` if you already have a default chat
  profile** — see "Known platform issue" below. Leave `is_default: false` and
  bind the KB to it explicitly after install (step 3).

### 1. Install the template — via the API, not the CLI

**Use `POST /api/templates/import`, not `tamtree template install`.** They
call the same installer underneath, but only the API path records
provenance (`template_installs` / `template_install_resources`, migration
`0089` — this is what powers `/templates`' "Installed packages" section and
the "From template · X vY" chip on every imported resource, shipped by
`archive/2026-08-11-extensions-and-provenance` in the planning repo).
Verified live: installing this exact package via the CLI left zero rows in
`template_installs` for the workspace; re-installing the identical package
via the API immediately produced one. The CLI command still exists and
still works — it's just invisible to this feature, which is worth knowing
since every sibling example's README (`delivery-exception-suite`,
`support-triage-suite`) tells you to use it too.

```bash
cd tamtree    # your clone of this repository
python3 - <<'PY'
import base64, io, pathlib, zipfile, httpx

root = pathlib.Path("examples/packages/medical-knowledge-assistant/template")
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
    for f in sorted(root.rglob("*.yaml")):
        zf.write(f, str(f.relative_to(root)))
b64 = base64.b64encode(buf.getvalue()).decode()

csrf = {"X-Tamtree-Client": "studio"}
with httpx.Client(base_url="http://localhost:8000", timeout=30.0) as client:
    client.post("/api/auth/login", json={"email": "dev@tamtree.local",
                                          "password": "tamtree dev sandbox"}, headers=csrf).raise_for_status()
    r = client.post("/api/templates/import", json={
        "data_base64": b64,
        "models": {"primary": "<chat-model-profile-id>", "embedder": "<embedding-model-profile-id>"},
        "acknowledged_grants": True,
    }, headers=csrf)
    print(r.status_code, r.json())
PY
```

`models` binds the agent's `model_slot: primary` directly to a concrete
`model_profile_id` at install time — deliberately *not* left to resolve
from the workspace default (see "Known platform issue"). `embedder` is
still required because `template.yaml` declares the slot, but it isn't
actually wired to the KB by the current install pipeline (§17.9 v1.0
freezes the package *format*; the full slot-to-field binding pipeline is
v1.1, decision D12) — step 3 binds the KB's embedding profile explicitly
instead.

A **409 `resource_exists`** means a same-named resource from a prior install
(CLI or API) is still in the workspace — delete it first (Studio, or the
matching `DELETE` endpoint) and retry; re-importing over an existing
same-named resource is not an update path (see "What a package deliberately
cannot carry" upstream in `https://docs.tamtree.io/developer-guide/package/templates/` — imports are always
fresh drafts).

Expect `201` with an `install_id` and the five resource ids
(`flows`/`agents`/`personas`/`knowledge_bases`/`policies`, keyed by their
package slug). Confirm provenance landed:

```bash
curl -s -H "Authorization: Bearer $TAMTREE_API_KEY" \
  "http://localhost:8000/api/templates/installs" | python3 -m json.tool
```

If you'd rather skip provenance and just get it running (e.g. scripting a
throwaway local test), the CLI is faster and needs no login/session:

```bash
uv run tamtree template install \
  examples/packages/medical-knowledge-assistant/template \
  --workspace <workspace-id> \
  --model primary=<chat-model-profile-id> \
  --model embedder=<embedding-model-profile-id> \
  --accept-grants
```

### 2. Publish the crew flow

Everything installs as a draft — nothing ships active. Publish over `/v1`:

```bash
FLOW_ID=$(curl -fsS -H "Authorization: Bearer $TAMTREE_API_KEY" \
  "http://localhost:8000/v1/flows?limit=200" \
  | python3 -c "import sys,json;print(next(f['id'] for f in json.load(sys.stdin)['items'] if f['name']=='Clinical desk (crew)'))")
curl -fsS -X POST -H "Authorization: Bearer $TAMTREE_API_KEY" \
  "http://localhost:8000/v1/flows/$FLOW_ID/publish"
```

(The flow's stored `name` is its YAML `display_name` — `Clinical desk
(crew)` — not the package slug `clinical-desk-crew`; the importer uses
`metadata.display_name or metadata.name` for every resource's row name.
Same applies to the agent: stored as `Clinical desk`, not `clinical-desk`.)

### 3. Bind the KB's embedding profile, then ingest a Merck Manual PDF

Bind the KB to your embedding profile **by name**, explicitly — don't rely on
`is_default` (see "Known platform issue"):

```bash
curl -fsS -X PATCH -H "Authorization: Bearer $TAMTREE_API_KEY" -H "Content-Type: application/json" \
  "http://localhost:8000/api/knowledge-bases/<kb-id>" \
  -d '{"embed_profile": "Ollama nomic-embed-text"}'
```

The KB ships **empty** — no documents travel with the package (§17.9), and
the manual is a copyrighted professional reference, so that rule does double
duty here. Point the ingest script at a copy you have the rights to:

```bash
MANUAL_PDF_PATH=/path/to/your/merck-manual.pdf \
  examples/packages/medical-knowledge-assistant/scripts/ingest-manual.sh
```

This uploads the PDF and fires `KbIngestWorkflow` on the `tamtree-system`
worker (parse via `pypdf` → chunk → embed via the KB's default embedding
profile → index). Check progress from the Knowledge page, or:

```bash
curl -s -H "Authorization: Bearer $TAMTREE_API_KEY" \
  "http://localhost:8000/api/knowledge-bases/<kb-id>/documents" | python3 -m json.tool
```

**Don't point this at the full ~4,000-page manual.** Verified live: the
ingest activity hit its heartbeat timeout partway through `pypdf` parsing a
20 MB / 4,114-page PDF in one blocking pass and the document ingest failed
outright (`status: error`, `"activity Heartbeat timeout"`). This package's
own verification pass instead extracted a 36-page excerpt covering just the
4 chapters the notebook's demo questions touch (Sepsis & Septic Shock, Acute
Abdomen incl. appendicitis, Hair Disorders, Traumatic Brain Injury — the
PDF's own bookmark outline gives exact page ranges per chapter, so this is a
`pypdf` `PdfWriter` page-range extraction, not a rewrite) and ingested that
instead — 167 chunks, `status: ready` within seconds. If you need the whole
manual searchable, this is a platform gap worth flagging (the parse activity
needs either heartbeating from inside the parse loop, or chunked/paginated
processing) rather than something to work around per-package.

### 4. Try it on the widget

```bash
tamtree_url=http://localhost:8000
curl -fsS -X POST -H "Authorization: Bearer $TAMTREE_API_KEY" -H "Content-Type: application/json" \
  "$tamtree_url/api/widgets" -d "{\"name\":\"Clinical Desk\",\"flow_id\":\"$FLOW_ID\",\"allowed_origins\":[\"http://127.0.0.1:8767\"],\"config\":{\"transparency\":\"grounded\"}}"
```

`config.transparency: "grounded"` is this package's Phase 3 pairing: while
the crew searches the manual you'll see a one-line status ("Using
knowledge_search…") in place of the plain typing dots, and if a reply is ever
retracted-and-regenerated or flagged by a guardrail (see the async-timing
finding below) the visitor gets a short, non-alarming note instead of the
swap happening silently. It changes nothing about authority — the scope
confirmation buttons and the emergency short-circuit below behave identically
whether this is `grounded` or the default `minimal`.

Copy the returned widget id into `demo/medical-desk.html`
(`data-widget-id="..."`), then:

```bash
examples/packages/medical-knowledge-assistant/demo/serve.sh
```

Open http://127.0.0.1:8767/medical-desk.html and ask the notebook's own 4
demo questions (listed on the page) — each should come back with a "Source:"
line naming the section the search hit. **Verified live: all 4 produced
correctly grounded, cited answers** from the actual excerpt content —
appendicitis (McBurney's point, appendectomy, mortality stats), sepsis
(Chapter 227), hair loss (alopecia areata vs androgenetic, treatments), TBI
(airway/ventilation/BP management) — and the out-of-scope refusal case
returned exactly the mandated string. See `demo/test-cases.md` for the full
table and two more findings worth reading before you rely on this pattern
elsewhere: `knowledge_search` tool-calls are non-deterministically flaky on
`gpt-4o-mini` (a malformed first attempt is common; occasionally the whole
run exhausts its iteration budget without ever producing an answer), and
mandatory-policy enforcement for a `policy_compliance`-type violation runs
**async** — logged accurately, but after the violating answer already
reached the visitor. `transparency: grounded`'s guardrail note (above) does
not close that gap for *this* case specifically: the live-observed violation
below graded as `action: block`, and the widget's note only fires for
`retract-and-regenerate` or `flag` — the two actions where the platform
actually takes back or marks a reply the visitor already has. `block` still
reaches the visitor with no visible signal at all, async timing or not; see
the finding for the exact detail.

## Scope confirmation: a `request_human_input(choices=...)` worked example

`template/agents/clinical-desk.yaml` is the first adopter of
`request_human_input`'s new optional `choices` argument (the harness change
that shipped alongside this update). Before searching, the agent checks
whether the question reads as the asker describing their **own or someone
else's current symptoms or situation** (e.g. "I have a fever and stomach
pain, what's wrong with me?") rather than asking for **general clinical
reference** (e.g. "what are the symptoms of appendicitis?"). If that's
ambiguous, it pauses and asks:

```python
request_human_input(
    "Are you looking for general clinical reference information, or "
    "describing a real, current situation?",
    choices=["General clinical reference", "I'm describing a real, current situation"],
)
```

The visitor sees this as a normal chat message with two tappable pill
buttons (the reply is still free text underneath — a visitor can type
something else entirely). If they confirm it's a real situation, the agent
does **not** search the manual or answer from it: it says plainly that this
tool is clinical reference material only, not care or diagnosis, and to
contact a clinician directly.

Note the ordering in the agent's instructions: an apparent **emergency**
(severe or sudden symptoms, head injury, chest pain, trouble breathing,
loss of consciousness, heavy bleeding) short-circuits *before* the
confirmation and goes straight to "contact emergency services now." A
confirmation step is a delay, and that is the one situation where a delay
costs something. Worth copying if you adapt this pattern: a
`request_human_input` gate is only appropriate where waiting is safe.

This is deliberately a **scope/routing** confirmation, not a clinical one —
the button never stands in for a medical decision (that would violate the
clinical-grounding policy's "never present a reply as a diagnosis for an
actual patient" rule and the clinical-voice persona's "never addressed to a
patient directly" boundary). It only decides which of two paths the
conversation takes: hand back manual excerpts, or hand back "see a
clinician." See `demo/test-cases.md` case 6 to try it.

## Known platform issue: `is_default` isn't scoped by modality

Found live while building this package, and worth knowing before you touch
model profiles in any workspace: `models_api._clear_default()` and
`modelresolver.PostgresModelResolver.resolve_profile(ws, name=None)` both key
purely on `model_profiles.is_default`, with **no `modality` filter**. In
practice that means:

- a workspace can have only **one** default model total, cutting across
  `chat` / `embedding` / `rerank` — marking a new embedding profile default
  silently un-defaults whatever chat profile was default;
- any agent left with no explicit `model_profile_id` (the pattern this
  package's sibling examples, `delivery-exception-suite` and
  `support-triage-suite`, both use) then resolves to *whatever* is left
  default, regardless of modality.

Reproduced live in this build: after marking `Ollama nomic-embed-text`
default, an unbound agent's crew run tried to `POST
http://localhost:11434/api/generate` (chat) against `nomic-embed-text` and
failed with `litellm.APIConnectionError: OllamaException - "nomic-embed-text"
does not support generate`.

**Workaround this package uses** (and recommends generally): bind explicitly
rather than relying on defaults — `model_slot: primary` on the agent
(resolved to a concrete id at template-install time) and `embed_profile` set
by name on the KB after install. Neither depends on `is_default`.

**Suggested real fix**, for whoever picks this up in the product repo: scope
both `_clear_default` (add `AND modality = :modality` to its `UPDATE`) and
the default branch of `resolve_profile` (add `AND p.modality = :modality`,
threading a `modality` argument through the `ModelResolver` Protocol and its
three implementations — `server/modelresolver.py`, `engine/stores.py`,
`ai/harness.py`) to the modality the caller actually needs. Every existing
caller already knows which modality it wants (a chat completion call, an
embed call), so this is additive — no call site needs to change behavior,
only gain a parameter.

## What this package deliberately does not do

- **No `plugin/` and no `mcp-tool/`.** The notebook does nothing beyond
  retrieval + chat, so there is no custom behavior to ship as code — the
  built-in Agent + KnowledgeBase primitives cover the whole thing.
- **No skill.** There's no separate reusable "policy text" the way
  `expense-review-kit`'s handbook skill is — the grounding rule is the whole
  point of the agent, so it lives directly in the agent's instructions plus
  the mandatory policy, not a skill an agent chooses to apply.
- **No eval suite.** Like `expense-review-kit`'s crew half: the agent's
  answers come from a real model over real retrieved text, so pinning exact
  reply text would assert fixture content, not behavior. What *is*
  deterministic — the refusal string for an out-of-scope question — is
  covered by manual test cases instead (`demo/test-cases.md`), the same
  reasoning `delivery-exception-suite` used for its own chat-only path.

## Uninstall

Template resources install like any other draft — archive/delete the flow
and agent from Studio, or delete the KB (which also drops its documents and
chunks) from the Knowledge page.
