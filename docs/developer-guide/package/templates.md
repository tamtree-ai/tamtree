# Template packages

Package workflows, agents and their settings as a template other people install and connect to their own accounts.

!!! info "Before you start"
    For anyone shipping workflows other people install. You need a workflow that works in your own workspace. To install a template instead, see [Installing a template](../../user-guide/workspace/install-a-template.md). Takes about 20 minutes.

A template package is a **zip of resources plus a contract about its
environment**. It carries flows, agents, personas, skills, policies and
declarative extensions: and it carries **no credentials, no endpoints and no
data**. Everything external is a slot the importer binds to their own
resource at install.

That is what makes a package portable: authored on one instance, bound and run on
another, with nothing but slots in between.

```sh
tamtree template package <flow-id> --workspace <workspace-id> -o suite.zip
tamtree template install suite.zip --workspace <other-workspace-id> --accept-grants
```

## What is in the zip

```
template.yaml                       ← the manifest: requires + resources
flows/intake.yaml
flows/triage-crew.yaml
agents/triage-lead.yaml
skills/triage-policy.yaml
knowledge/product-docs.yaml         ← config only; documents never ship
knowledge-sources/acme-tickets.yaml ← a declarative extension, along for the ride
```

Every file is an ordinary `apiVersion / kind / metadata / spec` resource: the
same YAML `tamtree pull` writes and `tamtree push` sends, so a package is
something you can keep in Git. Unknown keys are refused rather than ignored.

## `template.yaml`

```yaml
apiVersion: tamtree.dev/v1
kind: Template
metadata:
  name: support-triage-suite
  version: 1.0.0
  description: A complete support-triage package.
  license: Apache-2.0          # optional marketplace metadata (R10)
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

## The six requirement families

| Family | Binds to | Referenced from a resource by | Notes |
|---|---|---|---|
| `models` | the importer's model profile | `slot` | declares a capability (`chat`, `chat+tools`, `embeddings`), never a model name |
| `credentials` | the importer's credential | `slot` | declares a type (`slack_api`), never a value |
| `mcp` | a registered MCP server | `slot` | `tools:` are verified present at bind time |
| `knowledge` | an existing KB, or a config-only empty one | `slot` | `embedder:` must name a declared model slot |
| `plugins` | nothing: validated | *not a slot* | checked against the running registry at import; a missing or version-incompatible plugin fails the install |
| `tools` | nothing: informational | *not a slot* | tools are environment-bound (endpoints, credentials), so they never travel; the importer reconnects equivalents |

**Slot names are unique across every slot-bearing family**, so a resource's
`slot: primary` resolves to exactly one requirement. Declaring the same name in
two families is refused at parse time, naming both.

Two validations worth knowing because they catch real authoring mistakes:

- a `knowledge` slot whose `embedder` does not name a declared `models` slot is
  refused, with the fix in the message;
- a raw URL or endpoint anywhere a slot belongs fails the packaging lint. If you
  find yourself wanting to hardcode a host, you want a slot.

### Credential types travel on the package, not as a resource

`spec.credential_types` is a list on the package rather than an eighth resource
kind: a credential type is install-time vocabulary, not something a user
creates and edits. Giving it a kind would imply a CRUD surface that deliberately
does not exist.

## Packaging

```sh
tamtree template package <flow-id> --workspace <workspace-id> -o suite.zip
```

Packaging runs the secret scan. A key, token or raw URL that made it into a
resource fails here rather than in someone else's workspace: which is why
`journey.sh` in the worked example can block a release on it.

Fill in `license`, `publisher`, `homepage` and `repository` before you publish.
All four are optional and append-only, so every `template.yaml` written before
they existed still validates; a non-SPDX licence warns rather than refuses.

## Installing

```sh
tamtree template install suite.zip --workspace <workspace-id> \
  --model primary=<model-profile-id> \
  --credential notify=<credential-id> \
  --accept-grants
```

Four things happen, in order:

1. **The secret scan runs again**, on the receiving side. Trust is not
   transitive.
2. **Grants are shown and must be accepted**: see below.
3. **Slots are bound.** Every declared requirement must resolve, or the install
   fails as a whole. `requires.plugins` is checked against the running registry
   here, so a flow that pins a node the target does not have fails *before* it
   ships rather than at run time.
4. **Resources install as drafts.** Flows, agents and skills all arrive
   unpublished. **Nothing you ship activates itself**, and promotion runs the
   ordinary gate: including the eval thresholds attached to the flow.

### The grants prompt

Before an install proceeds, the package's consent summary is derived and
shown. It is computed from what the resources actually declare, not from a
description the author wrote:

| Grant | Derived from |
|---|---|
| **External endpoints** | the host of every declarative resource's operation (including each `load_options` dropdown, which is a real egress the config form performs and would be a dishonest omission) and, for a trigger, its poll's |
| **Credential types** | every credential requirement on every declarative resource |
| **Extensions added** | each `KnowledgeSource` / `Node` resource the package installs, with its version |

`tamtree template install` prints it and **refuses without `--accept-grants`**
when there is anything to confirm; the API enforces the same surface. Where a
host comes from a `{param.x}` template rather than a literal, it is marked
user-supplied rather than presented as a known destination.

A package with nothing to declare needs no flag: the prompt appears only when
there is something real to consent to.

## What a package deliberately cannot carry

| Not in a package | Why | What to do instead |
|---|---|---|
| Credentials | the whole point of a slot | declare a `credentials` requirement |
| Endpoints and URLs | they are environment, not content | declare an `mcp` slot or a param |
| Knowledge-base documents | data never travels in a package | bind a `knowledge` slot to an existing or empty KB |
| A code plugin | it is a wheel in the image, not data | declare it under `requires.plugins`; the importer's operator installs it |
| Runs, run history, credentials' values | not resources | none |

The plugin case is the one that surprises authors. If your package `requires` a
code plugin, your users' upgrade path runs through their operator, not
through your package. Say so in your README: and consider whether [a
declarative extension](declarative-extensions.md) could carry the same behaviour,
because that one *does* travel in the zip.

## Shipping a second version

Resources re-import. A **declarative extension needs its `version` bumped** or
the import is refused: every flow using it resolves it by name, so an
unversioned edit would change their behaviour silently. Flows and agents
re-import as drafts, as always.

The full rule, and the code plugin's very different upgrade story:
[Versioning and compatibility](versioning.md#how-each-artifact-upgrades).

## See also

- [The package journey](journey.md): one worked build, end to end, with the
  headless script that proves it.
- [Declarative extensions](declarative-extensions.md): the YAML tier that ships
  inside a package.
- [Config as code](../connect/config-as-code.md): the same resource YAML, driven
  from Git rather than a zip.
