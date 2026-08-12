# How to install and try it — quick reference

The narrative version (why this shape, findings, known platform issues) is
in `README.md`. This is the condensed command sequence — what this package's
own verification pass actually ran, in order.

## 0. Prerequisites

```bash
cd ~/sites/tamtree
make infra                      # Postgres + Redis + Temporal + MailPit
uv run tamtree db upgrade
uv run tamtree seed --dev       # prints the /v1 key ONCE — copy it
make dev                        # api --reload + Vite
make worker                     # BOTH Temporal workers — needed for crew chat AND KB ingest
```

```bash
ollama pull nomic-embed-text    # local embeddings, no API key
```

Create the embedding profile (`POST /api/models`, or Studio → Models):

```json
{
  "name": "Ollama nomic-embed-text",
  "provider": "ollama",
  "model": "nomic-embed-text",
  "modality": "embedding",
  "params": {"base_url": "http://localhost:11434"},
  "is_default": false
}
```

Leave `is_default: false` — see README's "Known platform issue" before you
touch any profile's default flag.

## 1. Install the template

```bash
uv run tamtree template install \
  examples/packages/medical-knowledge-assistant/template \
  --workspace <workspace-id> \
  --model primary=<chat-model-profile-id> \
  --model embedder=<embedding-model-profile-id> \
  --accept-grants
```

## 2. Publish the crew flow

```bash
FLOW_ID=$(curl -fsS -H "Authorization: Bearer $TAMTREE_API_KEY" \
  "http://localhost:8000/v1/flows?limit=200" \
  | python3 -c "import sys,json;print(next(f['id'] for f in json.load(sys.stdin)['items'] if f['name']=='Clinical desk (crew)'))")
curl -fsS -X POST -H "Authorization: Bearer $TAMTREE_API_KEY" \
  "http://localhost:8000/v1/flows/$FLOW_ID/publish"
```

## 3. Bind the KB's embedding profile, then ingest

```bash
curl -fsS -X PATCH -H "Authorization: Bearer $TAMTREE_API_KEY" -H "Content-Type: application/json" \
  "http://localhost:8000/api/knowledge-bases/<kb-id>" \
  -d '{"embed_profile": "Ollama nomic-embed-text"}'

MANUAL_PDF_PATH=/path/to/your/merck-manual.pdf \
  examples/packages/medical-knowledge-assistant/scripts/ingest-manual.sh
```

Don't point this at the full ~4,000-page manual — see README step 3. Use a
focused excerpt (a few chapters, extracted with `pypdf` `PdfWriter` from the
source PDF's own bookmark outline).

## 4. Create the widget and try it

```bash
curl -fsS -X POST -H "Authorization: Bearer $TAMTREE_API_KEY" -H "Content-Type: application/json" \
  "http://localhost:8000/api/widgets" \
  -d "{\"name\":\"Clinical Desk\",\"flow_id\":\"$FLOW_ID\",\"allowed_origins\":[\"http://127.0.0.1:8767\"]}"
```

Copy the returned id into `demo/medical-desk.html` (`data-widget-id="..."`), then:

```bash
examples/packages/medical-knowledge-assistant/demo/serve.sh
```

Open http://127.0.0.1:8767/medical-desk.html and ask the notebook's own 4
demo questions (listed on the page).

## Sanity checks along the way

```bash
# embedding profile actually reachable
curl -fsS -X POST -H "Authorization: Bearer $TAMTREE_API_KEY" \
  "http://localhost:8000/api/models/<embed-profile-id>/test"

# ingest status
curl -s -H "Authorization: Bearer $TAMTREE_API_KEY" \
  "http://localhost:8000/api/knowledge-bases/<kb-id>/documents" | python3 -m json.tool
```
