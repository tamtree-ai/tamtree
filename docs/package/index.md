# Packaging and distribution

*For: developers shipping something other people install. · Assumes: you can
already build what you want to ship, and now need it to travel.*

Tamtree has **three distribution artifacts**, and picking the wrong one is the
expensive mistake in this section — not because it is hard to fix, but because
each one has a different installer, a different upgrade story, and a different
answer to "does this work on Tamtree Cloud?".

## Which one are you building?

```mermaid
flowchart TD
    A[What are you shipping?] --> B{Workflows, agents,<br/>policies — things a<br/>workspace runs?}
    B -->|yes| T[**Template package**<br/>a zip of resources]
    B -->|no| C{New behaviour behind<br/>an SDK contract?}
    C -->|no| A
    C -->|yes| D{Can a spec express it?<br/>an HTTP call, config in,<br/>records out}
    D -->|yes| E[**Declarative extension**<br/>YAML in a template package]
    D -->|no| F[**Code plugin**<br/>a Python wheel]
```

| | Template package | Declarative extension | Code plugin |
|---|---|---|---|
| You write | flows, agents, personas, policies | one YAML resource | a Python class behind an SDK Protocol |
| Ships as | a zip | YAML **inside** a template package | a PyPI wheel |
| Installed by | a workspace admin, at runtime | a workspace admin, at runtime | an **operator**, into the image |
| Restart needed | no | no | yes — discovery is boot-time |
| Runs on Tamtree Cloud | ✅ | ✅ it is data | ⛔ self-host / verified image (SEC-G1) |
| Upgrades by | re-import | version bump + re-import | image rebuild + worker restart |
| Reach | whatever you composed | whatever the generic runtime expresses | anything Python can do |
| Page | [Template packages](templates.md) · [the worked journey](packages.md) | [Declarative extensions](declarative-extensions.md) | [Code plugins](plugins.md) |

**Start declarative.** If your extension is a REST endpoint, an auth shape and a
mapping from the response to records, a spec expresses it — and a spec installs
anywhere, Cloud included, with nobody's help. Reach for the code tier when a spec
genuinely cannot carry it: a vendor SDK, pagination the runtime does not model,
an in-process model, index lifecycle management.

The choice is not always yours: **which families accept which tier** is enforced,
not merely documented. `tamtree new extension --declarative --family vector_stores`
refuses and says why. The per-family answer is the tier column in
[Extension contracts](extension-contracts.md).

**A fourth option that is often the right one.** If your customization mainly
calls an external system that has its own credentials and its own deployment,
build an **MCP server** rather than any of the three. It runs as your own
process, upgrades independently, cannot be broken by a Tamtree release, and is
the official custom-tool path on Cloud. Scaffold one with
`tamtree new tool <name> --mcp`, and see [Custom tools](../extend/custom-tools.md).

## What each page in this section owns

The five documents this section replaced covered the manifest three times and
the tier choice twice, with no stated division of labour. Each page below now
owns exactly one subject, and links rather than restates:

| Page | Owns |
|---|---|
| [Template packages](templates.md) | the package format, slots and `requires`, install-time binding, the grants prompt |
| [The package journey](packages.md) | one worked end-to-end build: node + MCP tool + workflow + template, proven headlessly |
| [Declarative extensions](declarative-extensions.md) | the YAML tier — the spec, dropdowns, probe, polling triggers, clashes, eject |
| [Code plugins](plugins.md) | the code tier — scaffold, implement, host services, the dev loop, ship an image |
| [Extension contracts](extension-contracts.md) | the entry-point groups: which Protocol, which members, which tier, which registry key |
| [Manifest and capabilities](manifest-and-capabilities.md) | `tamtree-plugin.toml` and `ExtensionManifest` — every field, and what declaring one costs you |
| [Versioning and compatibility](versioning-and-compat.md) | `CONTRACTS_VERSION`, how to pin, what breaks a boot, how the spec `version` rule works |
| [Publishing](publishing.md) | PyPI and extras, the allowlist, the plugin set and its rollout, marketplace metadata, the verified bar |
| [Cloud extensibility](cloud-extensibility.md) | what runs where, per ladder rung, on self-host vs Cloud |

## The one-hour path

If you are starting from nothing and want a plugin loaded into a running studio:

1. [Code plugins](plugins.md) — steps 1 to 5. No Tamtree source checkout, no
   database until step 5.
2. [Manifest and capabilities](manifest-and-capabilities.md) when the manifest
   refuses your boot, which it will at least once.
3. [Extension contracts](extension-contracts.md) for the family you chose.
4. [Publishing](publishing.md) when it works and you want it on a real server.

## See also

- [Building on Tamtree](../extend/index.md) — the Builder section, for driving
  Tamtree from code rather than extending it.
- [Architecture §17.8](../architecture.md) — the normative spec behind this
  section, including the family capability matrix's "why" column.
