# Using the CLI

Drive Tamtree from a terminal or CI: sign in to an instance, move workspace config, run workflows, create projects and package them.

!!! info "Before you start"
    For developers, packagers and operators. You need Tamtree installed, or the [Docker setup](../../get-started/try-it.md) running. [CLI reference](../../reference/cli.md) lists every flag; this page is organised by what you want to do. Takes about 15 minutes to read.

## What it is

`tamtree` is one command with three jobs:

- it runs Tamtree's services (the API, the webhook receiver and the workers);
- it drives an instance from your terminal (contexts, sync, runs, evaluations, chat);
- it creates and packages the things you build (tools, crews, plugins, extensions, templates).

Every command that talks to an instance uses a context: a named instance address, API key and default workspace. Set one up once and the rest of this page works against it.

```sh
tamtree login https://tamtree.example --context prod --workspace $WS_ID
tamtree use prod
tamtree context ls
```

```mermaid
flowchart LR
    C["tamtree"] -- "context: local" --> L["Laptop<br/>Docker Compose"]
    C -- "context: staging" --> S["Staging instance"]
    C -- "context: prod" --> P["Production instance"]
```

!!! tip "Where the key is kept"
    `login` stores the key in your operating system's keyring when there is one, otherwise in `~/.tamtree/config.yaml` with `0600` permissions. It is never printed and never written into your project folder. `TAMTREE_CONFIG_DIR` changes where the config lives; `TAMTREE_CONTEXT_KEYRING=off` forces the file, which is what CI usually wants.

## Every command at a glance

| Group | Commands |
|---|---|
| [Contexts](#contexts) | `login`, `use`, `context ls` |
| [Config as code](#config-as-code) | `pull`, `push`, `diff` |
| [Creating projects](#creating-projects) | `new tool`, `new crew`, `new plugin`, `new extension` |
| [Compile and validate](#compile-and-validate) | `compile`, `validate` |
| [Day-to-day work](#day-to-day-work) | `dev`, `run`, `chat`, `replay`, `eval run` |
| [Packaging](#packaging) | `template package`, `template install`, `plugin test`, `extension eject` |
| [Running the services](#running-the-services) | `api`, `webhook`, `worker`, `all` |
| [Instance operations](#instance-operations) | `db upgrade`, `db provision-roles`, `seed`, `keys rotate-root`, `keys rotate-dek`, `plugin export-requirements`, `plugin rollout` |

`tamtree <command> --help` prints the options for any command, and [CLI reference](../../reference/cli.md) is the same list generated from the code, with every flag and default.

## Contexts

Contexts work like `kubectl` contexts or `gh` hosts. `local` is not special: the Docker setup on your laptop is just another context. That is why moving from your laptop to a hosted instance means switching context, not rewriting anything.

| Command | What it does |
|---|---|
| `tamtree login <url> [--key K] [--context NAME] [--workspace WS]` | Saves an instance address and API key under a context name (`default` unless you give one) and makes it current. Without `--key`, it uses `$TAMTREE_API_KEY`, then asks. |
| `tamtree use <name>` | Makes a context current. |
| `tamtree context ls` | Lists contexts; the current one is marked `*`. |

Every command that talks to an instance (`pull`, `push`, `diff`, `run`, `validate`, `dev`, `chat`, `replay`, `eval run`) takes `--context <name>` to use a context without switching to it.

A `config.json` written by an older version of `tamtree login` still works when `config.yaml` has no matching context, so you do not need to log in again after upgrading.

## Config as code

Export and import a whole workspace as YAML files, to move changes from development to staging to production. [Config as code](config-as-code.md) covers it in full.

| Command | What it does |
|---|---|
| `tamtree pull [--dir DIR] [--context NAME]` | Downloads the workspace's config as a folder of YAML files (`./tamtree-workspace` unless you give one). |
| `tamtree diff [--dir DIR] [--context NAME]` | Shows what a push would create or change. It exits with `1` when there is anything to push, which makes it a CI check. |
| `tamtree push [--dir DIR] [--context NAME]` | Uploads the local folder into the workspace, as drafts. |

`pull` and `push` both need a key with the `admin` scope.

## Creating projects

`tamtree new` creates a working project you can run and test straight away, not an outline to finish first.

| Command | What it creates |
|---|---|
| `tamtree new tool <name> [--mcp] [--dir D]` | A custom tool project. `--mcp` creates an MCP server project instead, the supported way to add custom tools on Tamtree Cloud (see [What runs where](../package/what-runs-where.md)). |
| `tamtree new crew <name> [--python] [--dir D]` | A code-first crew project: `pyproject.toml`, authoring code under `src/`, `tamtree.yaml`, a `dist/` folder for compiled YAML, and a test outline. |
| `tamtree new plugin <name> --family FAMILY [--dir D]` | A code extension package for one extension family, such as `--family knowledge_sources`. |
| `tamtree new extension <name> --declarative --family FAMILY [--dir D]` | A declarative (YAML) extension for one family. |

Not every family accepts both kinds. If you ask for a combination a family does not support, Tamtree refuses with the reason, instead of creating something that cannot load. [Extension contracts](../package/extension-contracts.md) lists which families take which kind.

## Compile and validate

| Command | What it does |
|---|---|
| `tamtree compile [path]` | Compiles a code project's authoring Python into workflow YAML under `dist/`. Uses the current folder unless you give a path. |
| `tamtree validate [path] [--against URL \| --context NAME]` | Checks a compiled workflow's step versions (`type_version`) and `apiVersion` against an instance. `path` can be a project folder (it validates `dist/flows/`), a `flows/` folder or one workflow YAML file. |

Two things you can rely on:

- Compiling always gives the same result. The same source and the same installed step definitions produce byte-identical YAML, so `tamtree compile && git diff --exit-code dist/` works as a CI check, and compiled files show clean differences in review.
- Compiling only happens on your side. Your authoring Python runs on your machine or in CI, nowhere else, and only the compiled YAML is sent to Tamtree. No Tamtree service ever imports your authoring code.

`validate --against` catches "compiles here, but the instance has a different step version" before you push, not after you deploy. It uses the API key stored by `tamtree login` for that address, or `$TAMTREE_API_KEY`.

## Day-to-day work

| Command | What it does |
|---|---|
| `tamtree dev [dir] [--context NAME] [--interval S] [--once]` | Watches a config folder or code project, and on each change validates it and pushes drafts to the context's workspace. `--once` does one pass and exits, for CI. Waits 1.0 s after the last change by default. |
| `tamtree run <flow> [--input JSON] [--watch] [--no-wait] [--timeout S] [--context NAME]` | Runs a workflow. `flow` is a local workflow JSON file, or a workflow id or name on the instance. `--input` is the trigger's data, as a JSON object or `@file.json`. `--watch` shows the run's think, act and observe events as they happen, with each step's tokens and cost. Default timeout 600 s. |
| `tamtree chat <flow> [--context NAME]` | A chat in your terminal with a crew workflow on the instance, with approval prompts shown inline. |
| `tamtree replay <run> --from <node-id> [--watch] [--timeout S] [--context NAME]` | Runs a run again from one step, reusing the results of the steps before it. Default timeout 120 s. |
| `tamtree eval run <suite> --flow F [--min-score N] [--json] [--timeout S] [--context NAME]` | Runs an evaluation suite against a published workflow and checks its weighted score. Exits with an error below `--min-score` (`1.0` by default), which makes it a CI check. `--json` prints the result for machines. Default timeout 300 s. |

Things to know:

- `dev` never pushes something invalid. An invalid edit prints the validator's error in plain words and keeps watching; nothing reaches the workspace until it validates.
- `eval run` needs a published workflow. Evaluations decide whether a version may go live, so the suite runs against the published version, not your draft.
- A workflow whose trigger expects data needs `--input`. Without it, the Manual Trigger sends one empty item, and expressions such as `{{ $json['topic'] }}` come out empty. The run usually succeeds and does the wrong work instead of failing. Pass the fields the trigger expects:

```bash
tamtree run topic-to-video --input '{"topic": "sea otters"}'
tamtree run topic-to-video --input @topic.json     # same, from a file
```

The input must be a JSON object, which becomes the fields of one item. A list or a plain string is refused before the run starts.

## Packaging

| Command | What it does |
|---|---|
| `tamtree template package <flow> --workspace WS [-o OUT]` | Exports a workflow and everything it uses as a template zip, checked for leaked secrets. |
| `tamtree template install <package> --workspace WS [--credential SLOT=ID] [--model SLOT=ID] [--accept-grants]` | Installs a template package as drafts, connecting each slot it declares to one of your credentials or models. You can repeat both flags. |
| `tamtree plugin test [path]` | Checks the plugin's manifest and runs the SDK's contract tests. Passing here is what counts as conformant. |
| `tamtree extension eject --family F --name N [--file YAML] [--workspace WS] [--out DIR]` | Turns a declarative extension into a code plugin project. This is one-way; you cannot turn it back. |

`template install` asks you to confirm what the package will be able to do (outside addresses it calls, credentials it wants, extensions it adds) with `--accept-grants`, but only when there is something to confirm. A package that declares nothing outside installs without the flag.

## Running the services

The same image runs every role, and the command picks the role. Docker Compose runs one `tamtree all` container; Kubernetes runs one Deployment per role.

| Command | What it runs |
|---|---|
| `tamtree api [--host H] [--port P] [--reload]` | The REST and SSE API, on `127.0.0.1:8000` by default. |
| `tamtree webhook [--host H] [--port P] [--reload]` | The small service that receives webhook triggers, on `127.0.0.1:8001` by default. |
| `tamtree worker [--queues Q,...] [--namespace N] [--debug]` | A Temporal worker. Default queues: `tq-default,tq-crew,tq-heavy,tq-io`. |
| `tamtree all` | A supervisor that runs the API, the webhook receiver and the run and system workers as child processes. |

!!! warning "Keep tq-crew served"
    If a worker's `--queues` leaves out `tq-crew`, crew runs (chats and Crew steps) never get picked up and stay `queued` for ever. Narrow the queues on purpose, and make sure something serves every queue.

`--debug` attaches a debugpy listener for development, and is refused when `TAMTREE_ENV=prod`.

## Instance operations

| Command | What it does |
|---|---|
| `tamtree db upgrade` | Applies Alembic migrations up to the latest. Run it as a separate job, never when the app starts. |
| `tamtree db provision-roles` | Gives the runtime database roles a `LOGIN` and password, from the runtime connection addresses. |
| `tamtree seed --dev [--ollama]` | Adds development sample data, safely repeatable. `--dev` is required, and it refuses to run against production. `--ollama` also adds a local Ollama model profile. |
| `tamtree keys rotate-root` | Re-encrypts every workspace's data key under the current root key. |
| `tamtree keys rotate-dek --workspace WS` | Replaces one workspace's data encryption key. |
| `tamtree plugin export-requirements [--out F] [--check]` | Writes the declared plugin set as the requirements file the image build uses. `--check` exits with `1` if it is out of date and writes nothing, for CI. |
| `tamtree plugin rollout [--wait] [--timeout S] [--interval S]` | Reports which components run the declared plugin set; `--wait` keeps checking until every one does. |

## Next

- [Config as code](config-as-code.md) covers what `pull`, `push` and `diff` move, and how to promote changes.
- [API](api.md) covers the same features over HTTP, and [Client SDKs](client-sdks.md) the generated clients.
- [Get set up](../../contributing/get-set-up.md) covers running Tamtree from source, where the service commands fit in.
- [CLI reference](../../reference/cli.md) lists every command and flag.
