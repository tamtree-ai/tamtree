# support-triage-suite

The worked example that exercises the whole Tamtree developer platform end to
end, with **zero external credentials** so it runs anywhere (including CI).

| Part | What it is | Platform surface |
|------|-----------|------------------|
| `plugin/` | A dependency-free heuristic **sentiment node** | Custom node, Path B (§20.5) |
| `mcp-tool/` | An **order-lookup** MCP server (`lookup_order`) | External tool, Path A (MCP) |
| `workflow/` | A code-first **intake pipeline** + **triage crew** | DP-B authoring SDK + `tamtree compile` |
| `template/` | The **template** that binds them via slots | §17.9 v2 `requires` (models, plugins, mcp, knowledge) |

`journey.sh` runs the full clone → install → compile → validate → push → test →
eval → package → install flow headlessly against a dev-loop instance and is
wired as release-blocking CI. See `docs/building-a-package.md` for the narrated
walkthrough.

## Quick start

```bash
pip install -e plugin           # provides nodes.sentiment
cd workflow && tamtree compile  # writes dist/ (determinism-gated)
uv run pytest tests             # testkit: the sentiment pipeline runs for real
```

Everything external is a **slot** the importer binds at install — the package
never carries an endpoint, key, or URL.
