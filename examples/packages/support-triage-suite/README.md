# support-triage-suite

The worked example that exercises the whole Tamtree developer platform end to
end, with **zero external credentials** so it runs anywhere (including CI).

| Part | What it is | Platform surface |
|------|-----------|------------------|
| `plugin/` | A dependency-free heuristic **sentiment node** | Custom node, Path B (§20.5) |
| `mcp-tool/` | An **order-lookup** MCP server (`lookup_order`) | External tool, Path A (MCP) |
| `workflow/` | A code-first **intake pipeline** + **triage crew** | DP-B authoring SDK + `tamtree compile` |
| `template/` | The **template** that binds them via slots | §17.9 v2 `requires` (models, plugins, mcp, knowledge) |
| `template/knowledge-sources/` | A **declarative knowledge source** — YAML, no Python | §17.8 declarative tier (G12) |
| `fixture-api/` | The ticket API that source reads | Keeps the example hermetic (no credentials) |

`journey.sh` runs the full clone → install → compile → validate → push → test →
eval → package → install flow headlessly against a dev-loop instance and is
wired as release-blocking CI. See `docs/building-a-package.md` for the narrated
walkthrough.

Its last step puts the **two extension tiers side by side**, which is the
clearest thing this package demonstrates: `plugin/` is code and is not usable
until the instance restarts; `template/knowledge-sources/acme-tickets.yaml` is
data and is usable the moment its package installs — no operator, no restart, and
it works on Tamtree Cloud. `docs/building-a-plugin.md` walks both.

## Quick start

```bash
pip install -e plugin           # provides nodes.sentiment
cd workflow && tamtree compile  # writes dist/ (determinism-gated)
uv run pytest tests             # testkit: the sentiment pipeline runs for real
```

Everything external is a **slot** the importer binds at install — the package
never carries an endpoint, key, or URL.
