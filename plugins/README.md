# `plugins/` — first-party optional integrations

Each subdirectory here is a **complete, separately published distribution** that
Tamtree happens to maintain: a vendor adapter, an optional integration, anything
the product ships but the kernel does not need. They are plugins in exactly the
sense `docs/developer-guide/package/extension-contracts.md` describes — discovered through entry points, validated
against a `tamtree-plugin.toml` at boot, reaching the platform only through the
SDK and `registry.host`.

This directory is a **sibling of `packages/`, not a child**, and that placement
is the legible form of import-linter **Rule 7**: nothing in `packages/*` may
import anything in `plugins/*`. If core code needs it, it is not a plugin.

## What belongs here

- A first-party integration that a default install can live without.
- Anything vendor-specific whose absence must not change kernel behaviour.

## What does not

- Anything the kernel needs to boot or run a flow — that is `packages/`.
- pgvector. It owns the `kb_chunks` table and the migration-0017 partial HNSW
  indexes, so it is core-hosted by nature rather than by accident.
- Third-party plugins. Those are never vendored into this repo; see below.

## The rules each plugin here follows

1. **Full distribution.** `pyproject.toml`, `tamtree-plugin.toml` inside the root
   import package, the module, `tests/`, `README.md`.
2. **A workspace member.** Listed in the root `pyproject.toml` under
   `[tool.uv.workspace] members` and `[tool.uv.sources]`, so ruff, ruff-format,
   `mypy --strict`, pytest and import-linter cover it like any package.
3. **Not in the default install.** Published as an optional extra of
   `tamtree-server` (`pip install tamtree-server[qdrant]`). A default install
   must still boot with pgvector only — that is what keeps the D10 microkernel
   claim literally true.
4. **Platform access through the SDK and `registry.host` only.** No import of
   `tamtree_server` internals, no module-level settings reads. Rule 7 forbids the
   other direction; this rule is the half that lint cannot check for you.
5. **Listed in Rule 7.** Add the module to `root_packages` *and* to Rule 7's
   `forbidden_modules` in the root `pyproject.toml`. A test enforces this
   (`packages/server/tests/test_plugins_home.py`) so a forgotten entry fails CI
   rather than leaving the plugin silently unprotected.

## Not to be confused with

- **`examples/plugins/`** — the third-party authoring *template*, deliberately
  not a workspace member. Copy it to start your own plugin.
  `plugins/` is ours and shipped; `examples/plugins/` is yours to copy.
- **`examples/packages/`** — template packages, which carry *declarative*
  extensions: YAML, no Python, installable at runtime on Cloud.

Third-party code plugins are installed into the image at build time — see
"Installing third-party plugins" in `docs/self-hosting/index.md`. They are never added
to this directory.
