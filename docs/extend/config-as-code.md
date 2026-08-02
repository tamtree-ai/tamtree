# Config as code

*For: Builders, Core · Assumes: an API key with the `admin` scope, and a
[context](cli.md#contexts) pointing at the instance.*

## What it is

Git sync exports a whole workspace's **config-tier state** as a tree of YAML
files, and imports that tree back as the desired state. It is the same
`apiVersion` / `kind` / `metadata` / `spec` envelope that template packages use,
but it behaves as a *sync* rather than a one-time install: resources reference
each other **by name**, the whole workspace travels rather than one flow's
closure, and an import **upserts** — creating what is absent, adding a new draft
version to what already exists.

Three commands, one directory:

```sh
tamtree pull --dir tamtree-workspace   # instance  → disk
tamtree diff --dir tamtree-workspace   # what would a push change?
tamtree push --dir tamtree-workspace   # disk → instance, as drafts
```

## When you'd use it

- **Review workflow changes in a pull request** instead of in an audit log.
- **Promote dev → staging → prod** by pushing the same tree to a different
  context.
- **Keep a workspace reproducible** — a fresh instance plus one `push` gets you
  back the flows, agents, skills, policies, model profiles, personas, and
  knowledge-base configuration.

## Walkthrough

```sh
# 1. Point at the source instance and take a snapshot.
tamtree login https://dev.tamtree.example --context dev --workspace $DEV_WS
tamtree pull --context dev --dir tamtree-workspace

git init tamtree-workspace && git -C tamtree-workspace add -A
git -C tamtree-workspace commit -m "workspace snapshot"

# 2. Edit YAML, review the change as a diff.
$EDITOR tamtree-workspace/flows/support-escalation.yaml

# 3. Preview against the target, then apply.
tamtree login https://tamtree.example --context prod --workspace $PROD_WS
tamtree diff --context prod --dir tamtree-workspace
tamtree push --context prod --dir tamtree-workspace
```

`diff` prints one line per file and exits `1` whenever a push would change
something — which makes it a drift check you can run in CI:

```
+ flows/new-triage.yaml — new, a push will create it
~ agents/expense-desk.yaml — changed, a push will update it
! flows/retired.yaml — only on the instance (a push never deletes)
```

## The directory layout

`tamtree pull` writes one directory per resource kind:

| Directory | Kind | Notes |
|---|---|---|
| `flows/` | `Flow` | |
| `agents/` | `Agent` | |
| `skills/` | — | Raw `SKILL.md` markdown, not an envelope |
| `policies/` | `Policy` | |
| `models/` | `ModelProfile` | |
| `personas/` | `Persona` | |
| `knowledge/` | `KnowledgeBase` | Configuration only — documents never travel |
| `knowledge-sources/` | `KnowledgeSource` | Declarative extensions |
| `nodes/` | `Node` | Declarative extensions |

Every file except skills is an envelope:

```yaml
apiVersion: tamtree.dev/v1
kind: Agent
metadata:
  name: expense-desk
spec:
  instructions: |
    You answer questions about expense claims …
  model_profile: reviewer-model      # by name
  persona: finance-desk              # by name
  skills: [expense-policy]           # by name
  knowledge_bases: [expense-handbook]
  policies: [no-approval-promises]
```

References are **names, not ids**. Import resolves each name against the target
workspace and refuses the push with `sync_ref_missing` if one is absent — which
is why pushing a whole directory works in one shot: the importer resolves the
closure in a single transaction.

## How it works

Under the hood the CLI zips the tree and calls two endpoints, both requiring the
`admin` scope:

| Endpoint | Used by |
|---|---|
| `GET /v1/sync/export` | `pull`, and `diff` (to fetch the remote side) |
| `POST /v1/sync/import` | `push` |

Four rules hold on every sync:

- **Secrets never travel.** No secret material appears in any serialized
  resource; credentials and model profiles are referenced by name, and the
  content is scanned at both export and import.
- **Everything arrives as a draft.** Activation stays behind the promotion gate,
  so a push can never publish something unevaluated.
- **Triggers arrive inert**, because drafts do not register triggers.
- **Imported skills go through the quarantine scan**, fail-closed — a skill that
  quarantines aborts the whole sync.

A push is **additive**: it never prunes remote resources that are absent locally.
That is why `diff` reports remote-only files with `!` rather than as deletions.

## Gotchas

- **`push` and `diff` walk seven directories, not nine.** The local file walk
  covers `flows/`, `agents/`, `skills/`, `policies/`, `models/`, `personas/` and
  `knowledge/`. A `pull` can write `knowledge-sources/` and `nodes/` — the server
  exports and imports both — but those files are **not** picked up by a
  subsequent `push`, `diff`, or `tamtree dev`. Declarative extensions currently
  need another route back to the instance.
- **Snapshot limits.** A snapshot is capped at 5 MB and 2000 files. Large
  knowledge bases do not travel here; the configuration does, the documents
  don't.
- **The push target is a workspace, not an instance.** The context's workspace is
  the destination; pushing the same tree to two workspaces on the same instance is
  a supported way to keep a staging copy.
- **`diff` exits non-zero on purpose.** Treat exit `1` as "there is something to
  push", not as a failure, unless drift is what you are gating on.

## See also

- **[CLI reference](cli.md)** — every flag on `pull`, `push`, `diff`, and the
  `tamtree dev` watch loop that pushes on save.
- **[Building a package](../building-a-package.md)** — the other direction:
  packaging one flow's closure for distribution, with slot binding.
- **[API reference](../api-reference.md)** — authentication and scopes.
- **[reference/schemas.md](../reference/schemas.md)** — the JSON Schema for
  every envelope on this page, generated from the models the server validates
  against. Point your editor at `schemas/` and the YAML completes itself.
