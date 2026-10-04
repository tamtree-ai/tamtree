# Package and share

Choose how to ship something other people install: a template package, a declarative extension or a code plugin.

!!! info "Before you start"
    For developers shipping something other people install. You should already be able to build what you want to ship; this section is about making it travel. Takes about 10 minutes to read.

## What it is

Tamtree has three kinds of package. Picking the wrong one is the costly mistake in this section. It is not hard to fix, but each kind has a different installer, a different way to upgrade, and a different answer to "does this work on Tamtree Cloud?".

## Which one are you building?

```mermaid
flowchart TD
    A["What are you shipping?"] --> B{"Workflows, agents,<br/>policies: things a<br/>workspace runs?"}
    B -- "yes" --> T["Template package<br/>a zip of resources"]
    B -- "no" --> C{"New behaviour behind<br/>an SDK contract?"}
    C -- "no" --> A
    C -- "yes" --> D{"Can a spec describe it?<br/>an HTTP call, settings in,<br/>records out"}
    D -- "yes" --> E["Declarative extension<br/>YAML in a template package"]
    D -- "no" --> F["Code plugin<br/>a Python wheel"]
```

| | Template package | Declarative extension | Code plugin |
|---|---|---|---|
| You write | workflows, agents, personas, policies | one YAML resource | a Python class that meets an SDK contract |
| Ships as | a zip | YAML inside a template package | a PyPI wheel |
| Installed by | a workspace admin, while Tamtree runs | a workspace admin, while Tamtree runs | an operator, into the image |
| Restart needed | no | no | yes: plugins are found when Tamtree starts |
| Runs on Tamtree Cloud | yes | yes, because it is data | no: self-hosted or a verified image only |
| Upgrade by | importing again | raising its version and importing again | rebuilding the image and restarting workers |
| Can do | whatever you put together | whatever the shared runtime can express | anything Python can do |
| Read | [Template packages](templates.md), [the package journey](journey.md) | [Declarative extensions](declarative-extensions.md) | [Code plugins](plugins.md) |

Start declarative. If your extension is a REST endpoint, a way of signing in, and a mapping from the response to records, a spec can describe it, and a spec installs anywhere, Cloud included, with nobody's help. Use a code plugin when a spec really cannot carry it: a vendor SDK, paging the runtime does not support, a model running inside the process, or managing an index's lifecycle.

You do not always get to choose. Which families accept which kind is enforced: `tamtree new extension --declarative --family vector_stores` refuses and says why. [Extension contracts](extension-contracts.md) lists the answer for each family.

### Often the right answer: an MCP server

If your customisation mainly calls an outside system with its own credentials and its own deployment, build an MCP server instead of any of the three. It runs as your own process, upgrades on its own schedule, cannot be broken by a Tamtree release, and is the official way to add custom tools on Cloud. Start one with `tamtree new tool <name> --mcp`; see [Custom tools](../add-capabilities/custom-tools.md).

## The pages in this section

Each page covers one subject and links to the others instead of repeating them:

| Page | Covers |
|---|---|
| [Template packages](templates.md) | the package format, slots and `requires`, connecting slots at install, the permissions prompt |
| [The package journey](journey.md) | one complete worked example: a step, an MCP tool, a workflow and a template, tested without a running instance |
| [Declarative extensions](declarative-extensions.md) | the YAML kind: the spec, dropdowns, connection tests, polling triggers, name clashes, ejecting |
| [Code plugins](plugins.md) | the code kind: creating, implementing, host services, the development loop, shipping an image |
| [Extension contracts](extension-contracts.md) | the entry-point groups: which protocol, which members, which kind, which registry key |
| [Manifest and capabilities](manifest-and-capabilities.md) | `tamtree-plugin.toml` and `ExtensionManifest`: every field, and what each declaration costs you |
| [Versioning and compatibility](versioning.md) | `CONTRACTS_VERSION`, how to pin, what stops Tamtree starting, how the spec `version` rule works |
| [Publishing](publishing.md) | PyPI and extras, the allowlist, the plugin set and rolling it out, marketplace details, the verified bar |
| [What runs where](what-runs-where.md) | what runs where, step by step up the customisation ladder, self-hosted compared with Cloud |

## The one-hour path

Starting from nothing, to get a plugin loaded into a running instance:

1. [Code plugins](plugins.md), steps 1 to 5. You need no copy of Tamtree's source, and no database until step 5.
2. [Manifest and capabilities](manifest-and-capabilities.md), when the manifest stops Tamtree starting, which it will at least once.
3. [Extension contracts](extension-contracts.md), for the family you chose.
4. [Publishing](publishing.md), when it works and you want it on a real server.

## Next

- [Developer guide](../index.md) covers driving Tamtree from code, as opposed to extending it.
- [Architecture](../../architecture.md), in Contributing, is the full specification behind this section, including why each family accepts the kinds it does; see its section on plugin packages.
