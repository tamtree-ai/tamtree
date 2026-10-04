# CLI reference

*For: Builders, Packagers, Core · Assumes: Tamtree installed, or the
[Compose quickstart](../../get-started/try-it.md) running.*

`tamtree` is one binary with three jobs: it **runs the services** (api, webhook,
workers), it **drives an instance** from your terminal (contexts, sync, runs,
evals, chat), and it **scaffolds and packages** the things you build (tools,
crews, plugins, extensions, templates).

Every remote-facing verb targets a **context** — a named instance URL, API key,
and default workspace. Set one up once and the rest of this page works against
it.

```sh
tamtree login https://tamtree.example --context prod --workspace $WS_ID
tamtree use prod
tamtree context ls
```

!!! tip "Where the key goes"
    `login` stores the key in your OS keyring when one is available, otherwise in
    `~/.tamtree/config.yaml` with `0600` permissions. It is never echoed and never
    written into your project directory. Override the config location with
    `TAMTREE_CONFIG_DIR`; force the file path (the CI posture) with
    `TAMTREE_CONTEXT_KEYRING=off`.

## The whole surface at a glance

| Group | Commands |
|---|---|
| [Contexts](#contexts) | `login` · `use` · `context ls` |
| [Config as code](#config-as-code) | `pull` · `push` · `diff` |
| [Scaffolding](#scaffolding) | `new tool` · `new crew` · `new plugin` · `new extension` |
| [Compile & validate](#compile-and-validate) | `compile` · `validate` |
| [The inner loop](#the-inner-loop) | `dev` · `run` · `chat` · `replay` · `eval run` |
| [Packaging](#packaging) | `template package` · `template install` · `plugin test` · `extension eject` |
| [Running the services](#running-the-services) | `api` · `webhook` · `worker` · `all` |
| [Instance operations](#instance-operations) | `db upgrade` · `db provision-roles` · `seed` · `keys rotate-root` · `keys rotate-dek` · `plugin export-requirements` · `plugin rollout` |

`tamtree <command> --help` prints the authoritative options for any command, and
**[reference/cli.md](../../reference/cli.md)** is the same tree generated from the
parser — every flag, every default. This page is the one organised by what you
are trying to do.

---

## Contexts

Named contexts work like `kubectl` contexts or `gh` hosts. `local` is not
special-cased — the Compose instance on your laptop is just another context, which
is what makes "works locally, works on Cloud" a re-bind rather than a rewrite.

| Command | What it does |
|---|---|
| `tamtree login <url> [--key K] [--context NAME] [--workspace WS]` | Store an instance URL + API key under a context name (default `default`) and make it current. Falls back to `$TAMTREE_API_KEY`, then an interactive prompt. |
| `tamtree use <name>` | Make a context current. |
| `tamtree context ls` | List contexts; the current one is marked `*`. |

Every remote verb (`pull`, `push`, `diff`, `run`, `validate`, `dev`, `chat`,
`replay`, `eval run`) accepts `--context <name>` to target one explicitly without
switching.

**Gotcha.** A pre-context `config.json` written by an older `tamtree login` is
still honored when `config.yaml` has no matching context, so an existing login
keeps working without a re-login.

## Config as code

Whole-workspace export and import as YAML — the dev → staging → prod promotion
path. Covered in full on **[Config as code](config-as-code.md)**.

| Command | What it does |
|---|---|
| `tamtree pull [--dir DIR] [--context NAME]` | Fetch the workspace's config as a YAML tree (default `./tamtree-workspace`). |
| `tamtree diff [--dir DIR] [--context NAME]` | Show what a push would create or update. Exits `1` when there is anything to push — the CI check. |
| `tamtree push [--dir DIR] [--context NAME]` | Upsert the local tree into the workspace **as drafts**. |

Both `pull` and `push` require the key's `admin` scope.

## Scaffolding

`tamtree new` renders a working project you can run and test immediately, not a
skeleton you have to finish first.

| Command | What it renders |
|---|---|
| `tamtree new tool <name> [--mcp] [--dir D]` | A custom-tool project. `--mcp` renders an MCP-server project — the supported path for custom tools on Tamtree Cloud (see [Cloud extensibility](../package/what-runs-where.md)). |
| `tamtree new crew <name> [--python] [--dir D]` | A code-first crew project: `pyproject.toml`, authoring code under `src/`, `tamtree.yaml`, a `dist/` for compiled YAML, and a testkit skeleton. |
| `tamtree new plugin <name> --family FAMILY [--dir D]` | A **code-tier** extension package for one extension family, e.g. `--family knowledge_sources`. |
| `tamtree new extension <name> --declarative --family FAMILY [--dir D]` | A **declarative-tier** (YAML) extension for one family. |

**Gotcha.** Not every family accepts every tier. Which families are code-tier,
declarative-tier, or both comes from the capability matrix in the architecture
spec — asking for a forbidden family/tier pair is refused with the reason, rather
than scaffolding something that cannot load.

## Compile and validate

| Command | What it does |
|---|---|
| `tamtree compile [path]` | Compile a code project's authoring Python into canonical flow YAML under `dist/`. Defaults to the current directory. |
| `tamtree validate [path] [--against URL \| --context NAME]` | Check a compiled flow's node `type_version` pins and `apiVersion` against a target instance. `path` may be a project root (validates `dist/flows/`), a `flows/` directory, or a single flow YAML file. |

Two properties are worth relying on:

- **Compilation is deterministic.** The same source and the same installed node
  manifests produce byte-identical YAML, so `tamtree compile && git diff --exit-code dist/`
  is a valid CI gate and compiled artifacts diff cleanly in review.
- **Compilation is local-only.** Authoring Python runs on your machine or in CI and
  nowhere else; the only thing that crosses the API is the compiled YAML. No
  Tamtree service ever imports your authoring code.

`validate --against` is what turns "compiles here, unknown node version there"
into a pre-push lint error instead of a deploy surprise. It uses the API key you
stored with `tamtree login` for that URL, or `$TAMTREE_API_KEY`.

## The inner loop

| Command | What it does |
|---|---|
| `tamtree dev [dir] [--context NAME] [--interval S] [--once]` | Watch a Git-sync tree or code project; on change, validate and live-push drafts to the context workspace. `--once` does a single validate-and-push pass and exits — the CI form. Default debounce 1.0s. |
| `tamtree run <flow> [--input JSON] [--watch] [--no-wait] [--timeout S] [--context NAME]` | Run a flow. `flow` is a path to a local flow-definition JSON file, or a flow id/name on the instance. `--input` supplies the trigger payload, as a JSON object or `@file.json`. `--watch` streams the run's think/act/observe events with per-step token and cost. Default timeout 600s. |
| `tamtree chat <flow> [--context NAME]` | A terminal chat harness against a crew flow on the instance, with human-in-the-loop approval prompts inline. |
| `tamtree replay <run> --from <node-id> [--watch] [--timeout S] [--context NAME]` | Re-execute a run from one node, reusing the upstream results. Default timeout 120s. |
| `tamtree eval run <suite> --flow F [--min-score N] [--json] [--timeout S] [--context NAME]` | Run an eval suite against a published flow and gate on its weighted score. Exits non-zero below `--min-score` (default `1.0`) — the CI gate primitive. `--json` prints a machine-readable verdict. Default timeout 300s. |

**Gotcha — `dev` failures do not push.** An invalid edit prints the validator's
plain-language error and keeps watching; nothing reaches the workspace until it
validates.

**Gotcha — `eval run` needs a published flow.** Evals gate promotion, so the suite
runs against the published version, not your working draft.

**A flow whose trigger expects data needs `--input`.** Without it the Manual
Trigger produces one empty item, and expressions like `{{ $json['topic'] }}`
resolve to nothing — the run generally succeeds and does the wrong work rather
than failing. Pass the fields the trigger expects:

```bash
tamtree run topic-to-video --input '{"topic": "sea otters"}'
tamtree run topic-to-video --input @topic.json     # same, from a file
```

It must be a JSON **object**: it becomes one item's fields. A list or a bare
string is refused before the run starts.

## Packaging

| Command | What it does |
|---|---|
| `tamtree template package <flow> --workspace WS [-o OUT]` | Export a flow and its closure as a template zip, secret-scanned. |
| `tamtree template install <package> --workspace WS [--credential SLOT=ID] [--model SLOT=ID] [--accept-grants]` | Install a template package as drafts, binding its declared slots. Both binding flags are repeatable. |
| `tamtree plugin test [path]` | Validate the plugin manifest and run the SDK contract tests. Green here is the conformance bar. |
| `tamtree extension eject --family F --name N [--file YAML] [--workspace WS] [--out DIR]` | Convert a declarative extension into a code-tier plugin project. **One-way** — there is no un-eject. |

**Gotcha — `--accept-grants`.** `template install` asks you to confirm what the
package will be able to do (external endpoints it calls, credentials it wants,
extensions it adds) only when there is something to confirm. A package that
declares nothing external installs without the flag.

## Running the services

One image, many roles — the role is the command. Compose runs a single
`tamtree all` container; Kubernetes runs one Deployment per role.

| Command | What it runs |
|---|---|
| `tamtree api [--host H] [--port P] [--reload]` | The REST + SSE API. Defaults `127.0.0.1:8000`. |
| `tamtree webhook [--host H] [--port P] [--reload]` | The thin webhook trigger ingress. Defaults `127.0.0.1:8001`. |
| `tamtree worker [--queues Q,...] [--namespace N] [--debug]` | A Temporal worker. Default queues `tq-default,tq-crew,tq-heavy,tq-io`. |
| `tamtree all` | A supervisor running api + webhook + runs/system workers as child processes. |

**Gotcha — drop `tq-crew` at your peril.** If a worker's `--queues` omits
`tq-crew`, crew runs (chat and crew-as-node) never get a poller and sit `queued`
forever. Narrow the queue set deliberately, and make sure something serves each
queue.

**Gotcha — `--debug` is dev-only.** It attaches a debugpy listener and is refused
under `TAMTREE_ENV=prod`.

## Instance operations

| Command | What it does |
|---|---|
| `tamtree db upgrade` | Apply Alembic migrations to head. Run as a job — never at app boot. |
| `tamtree db provision-roles` | Give the non-owner runtime roles a `LOGIN` and password from the runtime URLs. |
| `tamtree seed --dev [--ollama]` | Install idempotent dev fixtures. `--dev` is required and the command refuses to run against a production environment. `--ollama` also adds a local Ollama model profile. |
| `tamtree keys rotate-root` | Re-wrap every workspace DEK under the current root key. |
| `tamtree keys rotate-dek --workspace WS` | Rotate one workspace's data encryption key. |
| `tamtree plugin export-requirements [--out F] [--check]` | Render the declared plugin set as the image build's requirements file. `--check` exits `1` on drift and writes nothing — the gate form. |
| `tamtree plugin rollout [--wait] [--timeout S] [--interval S]` | Report which components are running the declared plugin set; `--wait` polls until every component has converged. |

## See also

- **[Config as code](config-as-code.md)** — what `pull`/`push`/`diff` move, and
  the promotion path they implement.
- **[API reference](api.md)** — the same surface over HTTP, plus the
  generated Python and TypeScript clients.
- **[Contributing](../../contributing/get-set-up.md)** — the local product loop the service
  commands sit inside.
- **[reference/cli.md](../../reference/cli.md)** — the exhaustive generated list.
