# Config as code

Keep a whole workspace in Git as YAML files, review changes as diffs, and push them from development to production as drafts.

!!! info "Before you start"
    For developers and teams that review changes in Git. You need an API key with the `admin` scope and a [context](cli.md#contexts) pointing at the instance. Takes about 15 minutes.

## What it is

Git sync exports a workspace's whole configuration as a folder of YAML files, and imports that folder back as the state the workspace should be in. The files use the same `apiVersion`, `kind`, `metadata` and `spec` format as template packages, but sync works differently from installing a template:

- resources refer to each other by name;
- the whole workspace moves, not just one workflow and what it uses;
- an import creates what is missing and adds a new draft version to what already exists.

Each command takes the folder's path:

```sh
tamtree pull --dir tamtree-workspace   # instance  → disk
tamtree diff --dir tamtree-workspace   # what would a push change?
tamtree push --dir tamtree-workspace   # disk → instance, as drafts
```

```mermaid
flowchart LR
    D["Dev workspace"] -- "tamtree pull" --> G["Git repo<br/>YAML files"]
    G -- "pull request,<br/>review the diff" --> G
    G -- "tamtree diff, then push" --> S["Staging workspace"]
    G -- "tamtree diff, then push" --> P["Production workspace"]
```

## When to use it

- Review workflow changes in a pull request.
- Promote changes from development to staging to production by pushing the same folder to a different context.
- Move **one** tested workflow to production without Git or an `admin` key? Use **Export** and **Import workflow** instead ([Move a workflow to production](../../user-guide/workflows/move-to-production.md)): it carries the published version, its evaluations and the files it loads, and updates the same workflow on every import.
- Rebuild a workspace's setup. A fresh instance plus one `push` brings back the workflows, agents, skills, policies, model profiles, personas and knowledge base settings, as drafts. Credentials, documents and published state do not come back; see below.

## Walk through it

```sh
# 1. Point at the source instance and take a snapshot.
tamtree login https://dev.tamtree.example --context dev --workspace $DEV_WS
tamtree pull --context dev --dir tamtree-workspace

git init tamtree-workspace && git -C tamtree-workspace add -A
git -C tamtree-workspace commit -m "workspace snapshot"

# 2. Edit YAML, review the change as a diff.
$EDITOR tamtree-workspace/flows/support-escalation.yaml

# 3. Open a pull request, have it reviewed, merge it.
# 4. Preview against the target, then apply.
tamtree login https://tamtree.example --context prod --workspace $PROD_WS
tamtree diff --context prod --dir tamtree-workspace
tamtree push --context prod --dir tamtree-workspace
```

`diff` prints one line per file. It exits with `1` whenever a push would create or change something, so you can use it in CI to catch drift; read `1` as "there is something to push", not as a failure. Lines marked `!` exist only on the instance and do not make a push change anything:

```
+ flows/new-triage.yaml — new, a push will create it
~ agents/expense-desk.yaml — changed, a push will update it
! flows/retired.yaml — only on the instance (a push never deletes)
```

## The folder layout

`tamtree pull` writes one folder per kind of resource:

| Folder | Kind | Notes |
|---|---|---|
| `flows/` | `Flow` | |
| `agents/` | `Agent` | |
| `skills/` | none | plain `SKILL.md` files, not in the envelope format |
| `policies/` | `Policy` | |
| `models/` | `ModelProfile` | |
| `personas/` | `Persona` | |
| `knowledge/` | `KnowledgeBase` | settings only; documents never move |
| `knowledge-sources/` | `KnowledgeSource` | declarative extensions |
| `nodes/` | `Node` | declarative extensions |

Every file except skills uses the envelope format:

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

References are names, not ids. The import looks up each name in the target workspace, and refuses the push with `sync_ref_missing` if one does not exist. A credential named in the files must already exist in the target workspace, with the same name, before you push. Because the import resolves everything in a single transaction, pushing a whole folder works in one go.

## After you push

A push only creates drafts, and triggers stay off. In the target workspace, publish each changed workflow and turn it on, in the editor ([Publish and turn it on](../../user-guide/workflows/editor-basics.md#publish-and-turn-it-on)) or over the API (`publish_flow`). Callbacks belong to each workspace's copy of a workflow and are not synced, so set them in each environment.

## How it works

The CLI zips the folder and calls two endpoints, both of which need the `admin` scope:

| Endpoint | Used by |
|---|---|
| `GET /v1/sync/export` | `pull`, and `diff` to fetch the instance's side |
| `POST /v1/sync/import` | `push` |

Four rules apply to every sync:

- Secrets never move. No secret appears in any exported file; credentials and model profiles are referred to by name, and the content is scanned for secrets on export and on import.
- Everything arrives as a draft. Publishing still goes through the evaluation check, so a push can never publish something untested.
- Triggers arrive switched off, because drafts do not register triggers.
- Imported skills go through the [safety check](../../user-guide/agents-and-ai/skills.md#how-a-skill-gets-to-an-agent). If it quarantines any skill, the whole sync stops. A secret found in the content also stops the sync.

A push only adds and updates. It never removes something from the instance because it is missing from your folder, which is why `diff` marks instance-only files with `!` instead of showing them as deletions.

## Things to know

- `push` and `diff` read seven folders, not nine: `flows/`, `agents/`, `skills/`, `policies/`, `models/`, `personas/` and `knowledge/`. `pull` can write `knowledge-sources/` and `nodes/`, and the server exports and imports both, but a later `push`, `diff` or `tamtree dev` does not pick those files up. Declarative extensions need another way back to the instance for now.
- A snapshot can be at most 5 MB and 2,000 files. Large knowledge bases do not move this way: their settings do, their documents do not.
- You push to a workspace, not an instance. The context's workspace is the destination, so pushing the same folder to two workspaces on one instance is a supported way to keep a staging copy.

## Next

- [Using the CLI](cli.md) covers every flag on `pull`, `push` and `diff`, and `tamtree dev`, which pushes each time you save.
- [Template packages](../package/templates.md) covers the other direction: packaging one workflow and what it uses for others to install.
- [API](api.md) covers authentication and scopes.
- [Resource schemas](../../reference/schemas.md) has the JSON Schema for every file format on this page. Point your editor at `schemas/` and it completes the YAML for you.
