# `packages/plugin-sdk` (`tamtree_plugin_sdk`)

The author-facing plugin kit (§20.5). A pure facade over `tamtree-sdk`: every
name is re-exported unchanged, so `tamtree_plugin_sdk.X is tamtree_sdk.X`
always holds (`tests/test_reexports.py` enforces it). Plugin authors depend on
this one package — no monorepo checkout needed — and an implementation built
against the facade satisfies the kernel registry's `isinstance` checks exactly
as if it had been built against `tamtree_sdk` directly.

This is the package a third-party plugin author should actually
`pip install` — never the workspace `tamtree-sdk` — because it has no
workspace-relative dependencies. See
[docs/package/plugins.md](../../docs/package/plugins.md).

## What's here

Two files, both re-export shims:

- `__init__.py` — Protocols, data types, the manifest schema, and the
  entry-point group constants, all pulled from `tamtree_sdk`.
- `testing.py` — the `*Contract` bases (`NodeContract`,
  `GuardrailDetectorContract`, etc.), `FakeContext`/`FakeExecutionContext`,
  `NodeTestKit`, `Cassette`, `RecordingTransport`. Gated behind the `testing`
  extra (`pip install tamtree-plugin-sdk[testing]`) — this is what
  `tamtree plugin test` runs against.

## Contracts

None of its own. Its only contract is identity-preservation with `tamtree_sdk`
— every name it exposes must be the *same object* the kernel checks against,
not a copy or a subclass. `test_reexports.py` is what makes a drift here a CI
failure instead of a plugin that passes locally and fails at boot.

## Depends on / depended on by

Depends only on `tamtree-sdk`. Depended on by example plugins
(`examples/plugins/tamtree-guardrail-example`,
`plugins/tamtree-vectorstore-qdrant`) and by the server's scaffolding
(`packages/server/tamtree_server/{eject_extension,scaffold_extension}.py`) —
`tamtree new plugin` output imports this, never `tamtree_sdk` directly.

## Start here

`__init__.py`'s docstring, then whichever Protocol your plugin implements —
same names as [`packages/sdk`](../sdk/README.md), so its README is the deeper
reference if you need it.
