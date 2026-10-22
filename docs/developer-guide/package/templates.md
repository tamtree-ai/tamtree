# Template packages

Package workflows, agents and their settings as a template other people install and connect to their own accounts.

!!! info "Before you start"
    For anyone shipping workflows other people install. You need a workflow that works in your own workspace. To install a template instead, see [Installing a template](../../user-guide/workspace/install-a-template.md). Takes about 20 minutes.

## What it is

A template package is a zip of resources, plus a list of what it needs from the environment it is installed into. It carries workflows, agents, personas, skills, policies and declarative extensions. It carries no credentials, no addresses and no data. Everything outside the package is a slot that the person installing it connects to one of their own resources.

```mermaid
flowchart LR
    A["Your workspace"] -- "tamtree template package" --> Z["suite.zip<br/>resources + slots"]
    Z -- "tamtree template install" --> B["Their workspace"]
    B -. "connect each slot to<br/>their own model, credential,<br/>MCP server, knowledge base" .-> Z
```

```sh
tamtree template package <flow-id> --workspace <workspace-id> -o suite.zip
tamtree template install suite.zip --workspace <other-workspace-id> --accept-grants
```

You package from one workflow: Tamtree adds everything it uses, such as its agents, skills, personas and declarative extensions.

## What is in the zip

```
template.yaml                       ← the manifest: requires + resources
flows/intake.yaml
flows/triage-crew.yaml
agents/triage-lead.yaml
skills/triage-policy.yaml
knowledge/product-docs.yaml         ← config only; documents never ship
knowledge-sources/acme-tickets.yaml ← a declarative extension, along for the ride
evals/triage-quality.yaml           ← only with --include-evals: gate suites + cases
assets/price-list.yaml              ← a file a Load Asset step reads…
assets/price-list/price-list-csv    ← …and its bytes, checked against its sha256
```

Every file is an ordinary `apiVersion / kind / metadata / spec` resource, the same YAML `tamtree pull` writes and `tamtree push` sends, so you can keep a package in Git. Unknown keys are refused.

## `template.yaml`

```yaml
apiVersion: tamtree.dev/v1
kind: Template
metadata:
  name: support-triage-suite
  version: 1.0.0
  description: A complete support-triage package.
  license: Apache-2.0          # optional marketplace metadata
  publisher: acme
spec:
  requires:
    models:
      - {capability: chat+tools, slot: primary}
      - {capability: embeddings, slot: embedder}
    credentials:
      - {type: slack_api, slot: notify}
    plugins:
      - {name: tamtree-nodes-sentiment, contracts: {plugin: "^1.0"}}
    mcp:
      - {slot: orders, description: Order-lookup MCP server, tools: [lookup_order_tool]}
    knowledge:
      - {slot: product-docs, description: Help-center KB, embedder: embedder}
  resources:
    - knowledge-sources/acme-tickets.yaml
    - agents/triage-lead.yaml
    - flows/intake.yaml
```

`contracts: {plugin: "^1.0"}` is the range of plugin contract versions the package works with; see [Versioning and compatibility](versioning.md).

## The seven kinds of requirement

| Kind | Connects to | A resource refers to it by | Notes |
|---|---|---|---|
| `models` | the installer's model profile | `slot` | names a capability (`chat`, `chat+tools`, `embeddings`), never a model |
| `credentials` | the installer's credential | `slot` | names a type (`slack_api`), never a value |
| `mcp` | a connected MCP server | `slot` | the `tools:` listed must exist on that server when it is connected |
| `knowledge` | an existing knowledge base, or a new empty one with these settings | `slot` | `embedder:` must name a declared model slot |
| `plugins` | nothing; checked | not a slot | checked against the plugins installed on the instance; a missing or incompatible plugin fails the install |
| `tools` | nothing; for information | not a slot | tools depend on the environment (addresses, credentials), so they never travel; the installer connects equivalent tools of their own |
| `apps` | nothing; checked | the App's `slug` | an App step's App and every version it pins must already be deployed where the package is installed; a missing one fails the install and is named |

Slot names are unique across all kinds, so a resource's `slot: primary` points at exactly one requirement. Using the same name in two kinds is refused when the file is read, and the message names both.

Packaging also refuses:

- a `knowledge` slot whose `embedder` does not name a declared `models` slot (the message says how to fix it);
- a raw address where a slot belongs. If you want to hard-code a host in a workflow or agent, you want a slot instead. A declarative extension's own operation host is fine: it is part of the extension, and installers see it in the permissions prompt.

### Credential types

`spec.credential_types` is a list on the package, not a separate kind of resource. A credential type only describes what a slot expects at install time; nobody creates or edits one.

## Package it

```sh
tamtree template package <flow-id> --workspace <workspace-id> -o suite.zip
```

`--version` picks what goes: `published` (the default; the draft goes instead, with a warning, when the workflow was never published), `draft`, or a version number. Sub-workflows go as their published versions too. `--include-evals` adds the evaluation suites that gate the workflows, with their cases, as `EvalSuite` resources; on install they are attached as gates again, so publishing stays gated. Each workflow's own test suite goes too, gate or not: a suite with `suite_kind: flow_tests` names its workflow in `flow`, and every case in it carries a `fixture` (the scope, trigger items and mocked steps the case runs with). The package refuses to parse if `flow` names no workflow in the package or a fixture is malformed. On install the suite is bound to the installed workflow, so its cases open under **Test with** in the editor; promoting into a workflow that already has tests replaces them with the package's.

An exported package records where it came from in `metadata.source`: the instance, the workflow's id, the version, and a hash of the exported definition. It is what lets a later install update the workflow instead of adding a copy (see [Ship a second version](#ship-a-second-version)). Catalog templates published from the app carry none.

Packaging runs the secret scan, so a key, token or raw address left in a resource fails here, on your side. The worked example's `journey.sh` uses this to block a release.

Before you publish, fill in `license`, `publisher`, `homepage` and `repository`. All four are optional and were added later, so older `template.yaml` files still validate. A licence that is not an SPDX identifier gives a warning, not an error.

## Install it

```sh
tamtree template install suite.zip --workspace <workspace-id> \
  --model primary=<model-profile-id> \
  --credential notify=<credential-id> \
  --accept-grants
```

Give one `--model` and one `--credential` for each model and credential slot the package declares; the example shows one of each. In the app, the *Import template* window asks you to connect them.

Four things happen, in order:

1. The secret scan runs again, on the installer's side.
2. The permissions are shown and must be accepted (see below).
3. Slots are connected. Every requirement must be met, or nothing is installed. `requires.plugins` is checked against the instance's installed plugins here, so a workflow that needs a step the instance does not have fails now, not when it runs.
4. Resources install as drafts. Workflows, agents and skills all arrive unpublished. Nothing you ship turns itself on, and publishing goes through the workflow's evaluations as usual.

### The permissions prompt

Before installing, Tamtree works out a summary of what the package will be able to do, from what its resources declare:

| Permission | Worked out from |
|---|---|
| Outside addresses | the host of every declarative resource's operation, including each `load_options` dropdown (the settings form calls it), and a trigger's polling address |
| Credential types | every credential requirement on every declarative resource |
| Extensions added | each `KnowledgeSource` and `Node` resource the package installs, with its version |

`tamtree template install` prints the summary, and refuses without `--accept-grants` when there is anything to confirm; the API applies the same rule. A host that comes from a `{param.x}` placeholder is marked as supplied by the installer.

A package with nothing to declare needs no flag.

## What a package cannot carry

| Not in a package | Why | Instead |
|---|---|---|
| Credentials | each installer uses their own | declare a `credentials` requirement |
| Addresses | they depend on the environment | declare an `mcp` slot or a setting |
| Knowledge base documents | data never travels in a package | connect a `knowledge` slot to an existing or empty knowledge base |
| A code plugin | it is a wheel in the image, not data | declare it under `requires.plugins`; the installer's operator installs it |
| Runs, run history, credential values | not resources | none |
| An App | it is a deployment, not data | the package requires it under `requires.apps`; deploy it first |
| A file over 5 MB | the package limit | upload it to the target workspace's Asset Library |

If your package needs a code plugin, your users upgrade through their operator, not through your package. Say so in your README, and consider whether [a declarative extension](declarative-extensions.md) could do the same job, because a declarative extension travels inside the zip.

## Ship a second version

Resources import again. To update what an earlier install created instead of adding copies, install with `--update` (in the app: **Workflows → Import workflow**):

```sh
tamtree template install suite.zip --workspace <workspace-id> --update --accept-grants
```

The workflow is matched by `metadata.source` against the latest earlier install of a package exported from the same workflow, then by exact name, and gets a new draft; its id, triggers, webhook URL and run history stay. Agents, skills, personas, policies, knowledge base settings and evaluation suites that the earlier install created get a new version. Nothing publishes by itself. [Move a workflow to production](../../user-guide/workflows/move-to-production.md) walks through it in the app. An install from the command line does not record provenance, so a later `--update` finds what it created by name.

A declarative extension must have its `version` raised, or the import is refused: every workflow using it finds it by name, so a change without a new version would quietly change what they do. Workflows and agents import again as drafts, as always.

[Versioning and compatibility](versioning.md#how-each-kind-upgrades) has the full rule, and how code plugins upgrade differently.

## Next

- [The package journey](journey.md): one complete worked example, with the script that tests it.
- [Declarative extensions](declarative-extensions.md): the YAML kind that ships inside a package.
- [Config as code](../connect/config-as-code.md): the same resource YAML, kept in Git instead of a zip.
