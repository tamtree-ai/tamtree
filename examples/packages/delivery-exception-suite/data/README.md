# Fixture data

Copied from the Project 3 notebook `data/` folder for local demos and KB ingest.

| File | Role |
|------|------|
| `customers.db` | SQLite: `customers` (12) + `lockers` (6) |
| `delivery_logs.csv` | Noisy delivery events (13 rows / 10 shipments) |
| `ground_truth.csv` | Eval labels aligned to log rows |
| `exception_resolution_playbook.pdf` | Ops playbook (ingest into the KB slot) |
| `playbook_pages.json` | Extracted page text used by MCP search |

**Do not add `config.json` here.** It holds API keys and must never ship in a
template or example package. Runtime fixtures for the MCP server live under
`../mcp-tool/src/delivery_ops_mcp/fixtures/` (JSON only, no secrets).
