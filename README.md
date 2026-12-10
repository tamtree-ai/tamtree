<p align="center">
  <img src="packages/frontend/public/favicon.svg" alt="Tamtree logo" width="88" height="88">
</p>

<h1 align="center">Tamtree</h1>

<p align="center">
  <strong>Durable workflows and AI agent crews, with people in the loop. Self-hosted.</strong>
</p>

<p align="center">
  <a href="https://github.com/tamtree-ai/tamtree/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/tamtree-ai/tamtree?label=release"></a>
  <a href="https://github.com/tamtree-ai/tamtree/pkgs/container/tamtree"><img alt="Docker image on GHCR" src="https://img.shields.io/badge/image-ghcr.io%2Ftamtree--ai%2Ftamtree-2496ed?logo=docker&logoColor=white"></a>
  <a href="https://github.com/tamtree-ai/tamtree/actions/workflows/ci.yml?query=branch%3Amain"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/tamtree-ai/tamtree/ci.yml?branch=main&label=CI"></a>
  <a href="#license"><img alt="License: FSL-1.1-ALv2, Apache-2.0 after two years" src="https://img.shields.io/badge/license-FSL--1.1--ALv2%20%E2%86%92%20Apache--2.0-blue"></a>
  <a href="https://github.com/tamtree-ai/tamtree/discussions"><img alt="GitHub Discussions" src="https://img.shields.io/github/discussions/tamtree-ai/tamtree"></a>
</p>

<p align="center">
  <a href="#quick-start"><b>Quick start</b></a> ·
  <a href="https://docs.tamtree.io/"><b>Docs</b></a> ·
  <a href="#see-it"><b>Screenshots</b></a> ·
  <a href="https://github.com/tamtree-ai/tamtree/discussions"><b>Discussions</b></a> ·
  <a href="https://www.tamtree.io/"><b>Website</b></a>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/readme/hero-dark.png">
    <img alt="The Tamtree workflow editor. A refund workflow has classified a customer message with an AI step and is holding at an approval step, with Approve and Reject buttons below the canvas." src=".github/assets/readme/hero-light.png" width="900">
  </picture>
</p>

**Tamtree** is an agent-first workflow orchestrator. Build pipelines and AI
agent crews in a visual editor, stop for a person wherever it matters, check
every run with guardrails and evaluations, and embed the result in your own
product. Runs are durable: they survive restarts and can wait days for a
webhook or an answer. Free to self-host, with nothing capped or locked.

## Quick start

You need **Docker with Compose v2** (`docker compose version`), `curl` and
`openssl`, and about 4 GB of free memory. On Windows, run these in WSL or Git
Bash.

**1. Download the latest release.** No clone and no build: the bundle holds
the Compose files, pinned to the published image.

```sh
curl -fsSL https://github.com/tamtree-ai/tamtree/releases/latest/download/tamtree-docker.tar.gz | tar xz
cd tamtree/deploy/docker
```

**2. Create your settings file with its two secrets.**

```sh
cp .env.example .env
printf 'TAMTREE_ROOT_KEY=%s\nTAMTREE_JWT_SECRET=%s\n' \
  "$(openssl rand -base64 32)" "$(openssl rand -base64 32)" >> .env
```

Keep `.env` safe. `TAMTREE_ROOT_KEY` encrypts every credential you store, and
they can't be recovered without it.

**3. Start Tamtree.**

```sh
docker compose up -d --wait
```

The first start pulls the images and sets up the database. It takes a minute
or two, and the command returns when everything is healthy.

**4. Create your account.** Open <http://localhost:8000/register>. The first
account becomes the owner of the instance; after that, people join by
invitation.

**5. Add a model.** In the app, go to **Set up → Models** and add a profile
for the provider you use (OpenAI, Anthropic, OpenRouter or AWS Bedrock)
with its API key. To run models on your own machine instead, see
[Local models](#local-models). Workflows without AI steps need no model.

**6. Run your first workflow.** Go to **Library → Templates**, install one
(*Onboarding router* needs no model at all), open it and click **Plan run**.
Or click **New workflow** and describe what you want: the Composer draws it
for you.

Next: [Your first workflow](https://docs.tamtree.io/get-started/first-workflow/)
walks through building one by hand.

### Everyday commands

Run these from `tamtree/deploy/docker`.

| To | Run |
|---|---|
| Start, or apply changes to `.env` | `docker compose up -d --wait` |
| Stop (your data is kept) | `docker compose down` |
| See what is running | `docker compose ps -a` |
| Follow the app's logs | `docker compose logs -f tamtree` |
| Upgrade to the latest release | Back up, run the `curl` line from step 1 again in the folder that holds `tamtree/`, then `docker compose up -d --wait` |
| Remove everything, data included | `docker compose down -v` |

Upgrading keeps your `.env` and data, and runs the database migrations for
you. Go one minor release at a time; see
[Compatibility](https://docs.tamtree.io/self-hosting/keep-it-running/compatibility/)
and [Backup and restore](https://docs.tamtree.io/self-hosting/keep-it-running/backup-restore/).

### Local models

Tamtree can bundle [Ollama](https://ollama.com/) so models run on your own
machine, with no API key:

```sh
echo 'COMPOSE_PROFILES=local-ai' >> .env     # every compose command now includes Ollama
docker compose up -d --wait
docker compose exec ollama ollama pull llama3.2
```

Then add a model profile with provider **Ollama (local)**, base URL
`http://ollama:11434` and model `llama3.2`. The `qdrant` profile adds a
vector store for knowledge bases the same way.

### Other ways to run it

- **A real server**, behind a domain with HTTPS, backups and secrets in
  files: [deploy/docker/README.md](deploy/docker/README.md).
- **Kubernetes:** the Helm chart, attached to each
  [release](https://github.com/tamtree-ai/tamtree/releases/latest):
  [deploy/helm/README.md](deploy/helm/README.md).
- **From source**, to work on Tamtree itself: `make bootstrap`, then
  `make dev` and `make worker`. [CONTRIBUTING.md](CONTRIBUTING.md) has the
  details.

## See it

<table>
  <tr>
    <td width="50%" valign="top">
      <img alt="A run of the refund workflow waiting for a person, with the request, Approve and Reject buttons, and the steps so far." src=".github/assets/readme/approval.png">
      <p><b>People in the loop.</b> A run stops before a risky step and waits, for minutes or days, until someone approves or rejects it. Nothing is lost if the server restarts meanwhile.</p>
    </td>
    <td width="50%" valign="top">
      <img alt="The refund workflow after a finished run. Each step shows a green tick and how many items passed through it; the branches that did not run are greyed out." src=".github/assets/readme/run-canvas.png">
      <p><b>See every run on the canvas.</b> Open a past run to see the path it took, what each step received and produced, what it cost, and which checks it passed.</p>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img alt="An agent crew in the editor: a lead agent that delegates to a billing analyst and a tech investigator, with the Composer panel beside it." src=".github/assets/readme/crew.png">
      <p><b>Agent crews.</b> A lead agent delegates to member agents, each with its own tools, skills, knowledge and model. Try it in the chat panel before you publish.</p>
    </td>
    <td width="50%" valign="top">
      <p><b>Also in the box</b></p>
      <ul>
        <li>Triggers: webhooks, schedules, polling, digests, chat</li>
        <li>Code steps in Python and JavaScript</li>
        <li>Knowledge bases and agent memory</li>
        <li>Guardrails, test cases and evaluation suites</li>
        <li>MCP: use MCP servers as tools, and serve your workflows as one</li>
        <li>A chat widget, a REST API, and Python and TypeScript clients</li>
        <li>Versions with diff and rollback, Git sync, audit log</li>
      </ul>
    </td>
  </tr>
</table>

## Why Tamtree

- **Runs that don't get lost.** Every workflow runs on
  [Temporal](https://temporal.io/), so a run survives restarts and deploys,
  and can wait days for a webhook or a person.
- **Pipelines and agent crews in one engine.** Mix fixed steps and AI agents
  in the same flow, with the same triggers, retries, logs and costs.
- **People in the loop.** Any step can stop for an approval or an answer and
  carry on when it arrives.
- **Evaluations that gate releases.** Guardrails check inputs and outputs, and
  a version whose evaluation suite fails does not go live.
- **MCP both ways.** Agents use MCP servers as tools, and Tamtree serves your
  flows to other agents as an MCP server.
- **Yours to run.** Self-hosted with Docker Compose or Helm, your choice of
  model provider (local models included), and nothing capped or locked.

## What is in it

- **Workflows** that survive restarts and run for as long as they need to:
  triggers, schedules, webhooks, retries, waits and approvals.
- **AI agents and crews** with tools, knowledge bases, memory and skills,
  using the model provider you choose, including local models.
- **Trust**: guardrails on inputs and outputs, test cases, evaluation suites,
  and gates that stop a version from going live when its evaluations fail.
- **Embedding**: a chat widget, a REST API with generated Python and
  TypeScript clients, and an MCP server.
- **Extensions**: nodes, connectors, guardrails, vector stores and more,
  built with the [plugin SDK](packages/plugin-sdk/) and installed as ordinary
  Python packages.
- **Operations**: multi-workspace with row-level isolation, roles and API keys,
  an audit log, budgets and usage, Git sync, Prometheus metrics and
  OpenTelemetry traces.

> **Status:** before 1.0. The `/v1` API and plugin contracts change only by
> addition, with a deprecation release before anything is removed; see
> [Compatibility promises](https://docs.tamtree.io/self-hosting/keep-it-running/compatibility/).
> [CHANGELOG.md](CHANGELOG.md) lists every change.

## Documentation

- **User and developer guides:** <https://docs.tamtree.io/>
- **How it works:** [Architecture](https://docs.tamtree.io/architecture/): the
  parts, the APIs and the ways to extend Tamtree, on one page.
- **Repository layout:** `packages/` holds the server, workers, editor and
  libraries; `plugins/` the bundled plugins; `clients/` the API clients;
  `examples/` example templates and plugins; `deploy/` Docker Compose, Helm and
  monitoring.

## Contributing

Bug reports, ideas and pull requests are welcome.
[CONTRIBUTING.md](CONTRIBUTING.md) explains how to run Tamtree from source and
which checks a change has to pass. Issues labelled
[good first issue](https://github.com/tamtree-ai/tamtree/labels/good%20first%20issue)
are a good place to start. Contributors accept the
[Contributor License Agreement](CONTRIBUTOR_LICENSE_AGREEMENT.md) once, on
their first pull request. Everyone taking part follows the
[Code of Conduct](CODE_OF_CONDUCT.md); how the project is run is in
[GOVERNANCE.md](GOVERNANCE.md).

**Found a security problem?** Please report it privately, as
[SECURITY.md](SECURITY.md) describes, not in a public issue.

## Community

- **Questions and ideas:** [GitHub Discussions](https://github.com/tamtree-ai/tamtree/discussions)
- **Bugs and feature requests:** [Issues](https://github.com/tamtree-ai/tamtree/issues/new/choose)
- **Docs:** <https://docs.tamtree.io/>
- **Website:** <https://www.tamtree.io/>

If Tamtree is useful to you, star the repository to follow new releases.

## License

Tamtree is **fair source**: free to install, modify and run, including in
production and for commercial work, with nothing capped or locked. You may not
offer it, or a fork of it, as a competing product or service. Every release
becomes Apache-2.0 two years after it is published. It is not open source in
the OSI sense, and we do not call it that.

You can run Tamtree for your business, build workflows for paying clients, and
use it as the engine behind a product you sell. You can't host it so that your
customers build their own workflows, and you can't resell it. The examples in
`LICENSE` that say "non-commercial" are examples only, not the full list of
what is allowed. Allowed and not-allowed uses are listed in the
[Licensing FAQ](https://docs.tamtree.io/get-started/licensing/#what-you-can-and-cant-do);
for anything else, email tamtreeio@gmail.com.

| Part | License |
|---|---|
| Everything not listed below (engine, server, editor, AI, nodes, `deploy/`) | [FSL-1.1-ALv2](LICENSE) |
| `packages/plugin-sdk/`, `packages/widget/`, `clients/`, `examples/`, `plugins/`, `schemas/` | Apache-2.0 (a `LICENSE` in each folder) |

The name and logo are trademarks: see [TRADEMARKS.md](TRADEMARKS.md).
Plain-language answers for companies, agencies, plugin authors and embedders:
[Licensing FAQ](https://docs.tamtree.io/get-started/licensing/).

## Star history

<a href="https://star-history.com/#tamtree-ai/tamtree&Date"><img alt="Star history of tamtree-ai/tamtree" src="https://api.star-history.com/svg?repos=tamtree-ai/tamtree&type=Date" width="600"></a>
