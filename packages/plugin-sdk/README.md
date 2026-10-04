# `packages/plugin-sdk` (`tamtree_plugin_sdk`)

The plugin contract (§20.5, D17). Everything a plugin author needs, and where
all of it is **defined**: the extension Protocols a plugin implements, the data
types they exchange, the `tamtree-plugin.toml` manifest schema (§17.8), the
entry-point group names, and `CONTRACTS_VERSION`, the semver a plugin pins
(`[contracts] sdk`). It depends on no Tamtree package. The kernel
(`packages/kernel`, `tamtree_kernel`, never published) imports from here and
re-exports none of it, so the class a plugin implements against is the one the
registry checks with `isinstance`.

This is the package a third-party plugin author should `pip install`: never the
workspace `tamtree-kernel`. See
[docs/developer-guide/package/plugins.md](../../docs/developer-guide/package/plugins.md).

## What's here

- `__init__.py` is the export surface: the Protocols, data types, manifest
  schema, group constants and `CONTRACTS_VERSION`. The distribution's version
  *is* `CONTRACTS_VERSION` (`_version.py`, read by hatch).
- The modules that define them, moved here from `tamtree_kernel` in the D17 split,
  history intact: `items`, `context`, `manifest`, `tools`, `extensions`,
  `http_client`, `curated`, and the rest. `scripts/sdk_split.toml` records which
  module went where.
- `testing/` holds the family `*Contract` bases (`NodeContract`,
  `ToolRuntimeContract`, …), the fakes (`FakeExecutionContext`, `FakeContext`),
  `NodeTestKit`, `Cassette` and `RecordingTransport`, behind the `testing` extra
  (`pip install tamtree-plugin-sdk[testing]`). `tamtree plugin test` runs these.

## Contracts

`tests/test_surface.py`: every exported name is defined here, each class once;
the kernel redefines none of them and re-exports none of them; importing this
package loads no kernel module. A second definition of a Protocol passes every
static check and fails a plugin at boot, so these are structural rather than
reviewed.

## Depends on / depended on by

Depends on `pydantic` and `httpx` (and `pytest` for `testing`). Depended on by
the kernel, by every package above it, by `plugins/*` and `examples/plugins/*`,
and by the scaffolder's output
(`packages/server/tamtree_server/{eject_extension,scaffold_extension}.py`).
`tamtree new plugin` generates code that imports this package, never `tamtree_kernel`.

## Start here

`__init__.py`, then whichever Protocol your plugin implements.
