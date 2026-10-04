# Migrating to contracts 2.0

Update a plugin built for contracts 1.x so it loads on a Tamtree that requires contracts 2.0.

!!! info "Before you start"
    For anyone with a plugin built against contracts 1.x, and operators upgrading an instance that loads one. Your plugin should work today. Takes about 30 minutes.

Contracts 2.0 is the first incompatible release of the plugin contract. It
comes from separating the SDK from the kernel: the contract moved out of the kernel into
its own published package, **`tamtree-plugin-sdk`**, and it got narrower on the
way. A 1.x plugin is refused at boot, with both version numbers named, until
it is migrated. Nothing loads half-migrated.

Most plugins need four mechanical changes and nothing else.

## Plugin authors: the checklist

### 1. Depend on the plugin SDK, and only on it

```toml
# pyproject.toml
[project]
dependencies = ["tamtree-plugin-sdk"]

[project.optional-dependencies]
testing = ["tamtree-plugin-sdk[testing]"]
```

The kernel (`tamtree-kernel`, formerly `tamtree-sdk`) is never published. A
plugin that imports it installs from a monorepo checkout and nowhere else.

### 2. Rewrite your imports

Every plugin-facing name is now defined in `tamtree_plugin_sdk`. The codemod
that did this for the monorepo also works on your checkout:

```sh
# from a Tamtree checkout
uv run python scripts/codemod_sdk_split.py ~/src/my-plugin
```

It rewrites `from tamtree_sdk import …` (and `tamtree_plugin_sdk` imports from
the old facade) name by name to where each name now lives, including
`monkeypatch.setattr("tamtree_sdk.…")` targets. It prints a **warning for every
line left importing the kernel**. Those lines are yours to fix, and the next
three sections are what they will be.

### 3. `register(registry)` becomes `register(registrar)`

A `tamtree.plugins` callable now receives a **`PluginRegistrar`**, not the
`PluginRegistry`. It has two members:

| 1.x | 2.0 |
|---|---|
| `def register(registry: PluginRegistry)` | `def register(registrar: PluginRegistrar)` |
| `registry.host` | `registrar.host` (unchanged behaviour, still `None` on ephemeral registries) |
| `registry.register(group, name, obj, plugin="my-plugin")` | `registrar.register(group, name, obj)`, with no `plugin=` |
| `registry.vector_stores()`, `registry.credential_types()`, … | not available: a plugin cannot read other families |

The registrar is bound to your plugin's manifest, so registrations are
attributed to you automatically, and a plugin can no longer register under
another plugin's name. Test your `register` without a registry:

```python
from tamtree_plugin_sdk import GROUP_VECTOR_STORES
from tamtree_plugin_sdk.testing import RecordingRegistrar

registrar = RecordingRegistrar()
register(registrar)
assert registrar.get(GROUP_VECTOR_STORES, "myvendor") is not None
```

### 4. Pin `^2.0`

```toml
# tamtree-plugin.toml
[contracts]
sdk = "^2.0"
```

Pin low, as before: see [Versioning and compatibility](versioning.md).

## What left the contract

If the codemod warned about one of these, the change is a design one, not a
rename:

- **Application hooks.** `AuthProvider`, `WorkspaceResolver`,
  `EntitlementGate`, `AuditSink` (and `AuditEntry`, `WorkspaceContext`), plus
  `IdempotencyStore`. These are implemented by the application, not by plugins.
  A registrar refuses `register_hook` by name, at boot. A plugin that shipped an
  audit sink for a SIEM becomes application code: an `ee/` module or a
  self-hoster's own boot code.
- **`ExecutionContext.emit_event`.** Run events are the engine's wire format,
  and no plugin node ever emitted one. `FakeExecutionContext.events` went with
  it.
- **Schema inference and drift.** `validate_schema` and `SCHEMA_TYPES` (the
  dialect a manifest may declare) are still public. `infer_schema`,
  `merge_schemas`, `contract_fields`, `detect_drift` and `ContractField` are
  engine behaviour, now kernel-only.
- **`accepts_binary_store`**, a helper for *callers* of `ToolRuntime`, is
  kernel-only. `ToolRuntime` itself and everything in its signature are public.

The full list, with the reasoning for each, is the 2.0.0 entry in
`tamtree_plugin_sdk/_version.py`.

## Operators

- **Plugins built for 1.x are refused at boot** with a message naming both
  versions. Upgrade the plugin before or with the instance.
- **An explicit `TAMTREE_PLUGINS_ALLOWED` list** must name `tamtree-kernel`
  where it named `tamtree-sdk`. The kernel registers the OSS default hooks under
  its own plugin name, and an allowlist without it refuses them, loudly, at
  boot. An empty allowlist (all installed plugins) needs no change.

## Contributors to the monorepo

- `packages/sdk` is `packages/kernel`, `tamtree_sdk` is `tamtree_kernel`, and
  the plugin contract is `packages/plugin-sdk`.
- **After pulling, run `uv sync --all-extras` once.** `uv run` does not remove
  packages, so the old `tamtree-sdk` install stays in `.venv`, and its stale
  entry point makes every plugin discovery refuse to boot.
- A branch cut before the separation converges with one run of
  `scripts/codemod_sdk_split.py`: it reads both old names and writes the new ones.

## See also

- [Code plugins](plugins.md): the walkthrough, written for 2.0.
- [Extension contracts](extension-contracts.md): every family, its Protocol
  and its contract base.
- [Versioning and compatibility](versioning.md): how the contract
  version works.
