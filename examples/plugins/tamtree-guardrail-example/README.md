# tamtree-guardrail-example

A worked, minimal Tamtree **guardrail** plugin — the copy-me starting point for
authoring your own. It implements one `GuardrailDetector`
(`BannedPhraseDetector`, in `tamtree_guardrail_example/detector.py`) that blocks
text containing a configured phrase, registered through the `tamtree.guardrails`
entry point. Everything a real plugin needs is here in miniature: the detector,
a `tamtree-plugin.toml` manifest, an entry point, and a contract-test suite.

This example lives under `examples/` — it is **not** a workspace member. It is
loaded only by an explicit `pip install` or via `TAMTREE_DEV_PLUGINS_DIR` on a
dev instance. Copy the directory out of the repo to start your own plugin.

## Author workflow (§20.5)

1. **`pip install tamtree-plugin-sdk`** — the public SDK carries the extension
   Protocols (`GuardrailDetector`, `DetectorVerdict`, `GuardrailContext`, …) and
   the per-Protocol contract-test bases under `tamtree_plugin_sdk.testing`.
2. **Implement the Protocol** — a class with `name`, `passes`, and an
   `async def check(self, text, ctx) -> DetectorVerdict`. See `detector.py`.
3. **Write `tamtree-plugin.toml`** — shipped *inside* your root import package
   (sibling of `__init__.py`), declaring `[plugin] name/version/kinds`,
   `[capabilities] permissions`, the `[contracts] sdk` semver you built against,
   and your `[entry_points]`.
4. **`tamtree plugin test`** — runs the SDK contract suites plus your own tests
   against your implementation.
5. **Publish to PyPI** — a normal wheel; the entry point makes it discoverable.
6. **Users `pip install`** your package (or point `TAMTREE_DEV_PLUGINS_DIR` at
   it during development). At boot the registry discovers the entry point,
   validates the manifest, and loads the detector.

## Local commands

```bash
# Install this example (editable) with its test extras.
pip install -e '.[testing]'

# Run the contract + focused tests exactly as the CLI does.
tamtree plugin test .

# Live-dev against a dev Compose instance: the registry scans this directory
# for plugins at boot. Dev-only — a production boot refuses the variable.
TAMTREE_DEV_PLUGINS_DIR=/path/to/examples/plugins docker compose up
```

## The manifest

Every Tamtree plugin ships a `tamtree-plugin.toml` inside its root import
package. It names the plugin, lists its `kinds` (here `["guardrail"]`), declares
any capability `permissions` it needs (none here), and pins the
**contract-semver** it was built against (`[contracts] sdk = "^2.0"`) so the host
can refuse an incompatible plugin at load time.
