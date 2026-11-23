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
eval → package → install flow headlessly against a dev-loop instance. It is a
local journey, **not** a CI gate — no workflow references it. See
`https://docs.tamtree.io/developer-guide/package/journey/` for the narrated walkthrough.

Step 9 puts the **two extension tiers side by side**, which is the clearest thing
this package demonstrates: `plugin/` is code and is not usable until the instance
restarts; `template/knowledge-sources/acme-tickets.yaml` is data and is usable the
moment its package installs — no operator, no restart, and it works on Tamtree
Cloud. `https://docs.tamtree.io/developer-guide/package/declarative-extensions/` and `https://docs.tamtree.io/developer-guide/package/plugins/` walk them.

Step 10 then shows that the restart the code tier needs **costs nothing**: it
declares a plugin set, recycles the deployment into it, and asserts that a durable
run mid-flight across the recycle completed *and resumed rather than restarted*,
while the newly declared plugin appears in the inventory. It needs
`$TAMTREE_RECYCLE_CMD` (on Compose: `make plugins-recycle`) or
`$TAMTREE_RELOAD_CMD`, and skips loudly with neither. See `https://docs.tamtree.io/self-hosting/`
§ *Updating plugins without downtime*.

## Quick start

```bash
pip install -e plugin           # provides nodes.sentiment
cd workflow && tamtree compile  # writes dist/ (determinism-gated)
uv run pytest tests             # testkit: the sentiment pipeline runs for real
```

Everything external is a **slot** the importer binds at install — the package
never carries an endpoint, key, or URL.
