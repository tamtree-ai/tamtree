# Plugins

Everything extensible in Tamtree — guardrail detectors, eval judges, memory /
knowledge / skill sources, vector-store adapters, credential providers, and
nodes — is a **plugin**: a standalone PyPI package discovered through Python
entry points. No monorepo checkout is needed (§20.5).

## The author kit

```sh
pip install tamtree-plugin-sdk
```

`tamtree-plugin-sdk` re-exports the authoring Protocols, the `tamtree-plugin.toml`
manifest schema (§17.8), and the contract-test bases (via
`tamtree_plugin_sdk.testing`) — one dependency, no source checkout. The
re-exported types are identical to the runtime's, so the registry's boot-time
`isinstance` checks pass.

## Anatomy of a plugin

```
my-guardrail/
  pyproject.toml            # declares the tamtree.<family> entry point
  tamtree-plugin.toml       # manifest: name, version, contracts, capabilities
  my_guardrail/__init__.py  # the implementation (a Protocol impl)
  tests/                    # a contract-test subclass from tamtree_plugin_sdk.testing
```

The worked example — a `BannedPhraseDetector` guardrail — ships in-repo at
[`examples/plugins/tamtree-guardrail-example/`](https://github.com/tamtree/tamtree/tree/main/examples/plugins/tamtree-guardrail-example).

## Validate it

```sh
tamtree plugin test path/to/my-guardrail
```

`tamtree plugin test` validates the manifest, then runs the plugin's contract
suite in an isolated subprocess. A bad or missing manifest exits non-zero before
any test runs.

## Live-develop against a running instance

Mount a directory of plugin checkouts and Tamtree editable-installs and loads
each at boot:

```sh
export TAMTREE_DEV_PLUGINS_DIR=/path/to/plugins
```

This is a **development-only** feature: a production boot with
`TAMTREE_DEV_PLUGINS_DIR` set **refuses to start**. Discovery is also gated by
the `TAMTREE_PLUGINS_ALLOWED` allowlist (SEC-G1) — the dev path must not be
bypassable.

## Quarantine

Prompt-bearing content that enters through a plugin — skills from a skill source,
imported agent instructions — is scanned and held in **quarantine until clean**
(D6). A source cannot bypass the scan.
