<p align="center">
  <img src="packages/frontend/public/favicon.svg" alt="Tamtree logo" width="88" height="88">
</p>

<h1 align="center">Tamtree</h1>

<p align="center">
  <strong>Durable workflows and AI agent crews, with people in the loop. Self-hosted.</strong>
</p>

<p align="center">
  <a href="https://github.com/tamtree-ai/tamtree/actions/workflows/ci.yml?query=branch%3Amain"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/tamtree-ai/tamtree/ci.yml?branch=main&label=CI"></a>
  <a href="#license"><img alt="License: FSL-1.1-ALv2, Apache-2.0 after two years" src="https://img.shields.io/badge/license-FSL--1.1--ALv2%20%E2%86%92%20Apache--2.0-blue"></a>
  <a href="https://docs.tamtree.io/"><img alt="Docs" src="https://img.shields.io/badge/docs-docs.tamtree.io-ea580c"></a>
  <a href="https://github.com/tamtree-ai/tamtree/discussions"><img alt="GitHub Discussions" src="https://img.shields.io/github/discussions/tamtree-ai/tamtree"></a>
</p>

**Tamtree** is an agent-first workflow orchestrator. Build durable pipelines
and AI agent crews in a visual editor, keep a person in the loop where it
matters, check every run with guardrails and evaluation gates, and embed the
result in your own product as a widget or an API. Free to self-host, with
nothing capped or locked. Fair source: see [License](#license).

> **Status:** before 1.0. The `/v1` API and plugin contracts change only by
> addition, with a deprecation release before anything is removed; see
> [Compatibility promises](https://docs.tamtree.io/self-hosting/keep-it-running/compatibility/). [CHANGELOG.md](CHANGELOG.md)
> lists every change.

## Why Tamtree

- **Runs that don't get lost.** Every workflow runs on Temporal, so a run
  survives restarts and deploys, and can wait days for a webhook or a person.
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

## Quickstart

You need Docker with Compose v2, and `openssl`.

```sh
git clone https://github.com/tamtree-ai/tamtree.git
cd tamtree/deploy/docker
cp .env.example .env
printf 'TAMTREE_ROOT_KEY=%s\nTAMTREE_JWT_SECRET=%s\n' \
  "$(openssl rand -base64 32)" "$(openssl rand -base64 32)" >> .env
docker compose up -d --build
```

The first run builds the Tamtree image, which takes a few minutes. When the
containers are healthy, open <http://localhost:8000/register> and create an
account. The first account on an instance becomes its owner; after that,
people join by invitation.

Keep `.env` safe: `TAMTREE_ROOT_KEY` encrypts every credential you store, and
they cannot be recovered without it. Running Tamtree for real, behind a
domain, with backups and secrets in files:
[deploy/docker/README.md](deploy/docker/README.md). On Kubernetes:
[deploy/helm/README.md](deploy/helm/README.md).

## What is in it

- **Workflows** that survive restarts and run for as long as they need to,
  on [Temporal](https://temporal.io/): triggers, schedules, webhooks, retries,
  waits and approvals.
- **AI agents and crews** with tools, knowledge bases, memory and skills,
  using the model provider you choose, including local models.
- **People in the loop**: approval steps, and runs that pause for a person and
  carry on when they answer.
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

## Documentation

- **User and developer guides:** <https://docs.tamtree.io/>
- **How it works:** [Architecture](https://docs.tamtree.io/architecture/): the parts, the APIs and the
  ways to extend Tamtree, on one page.
- **Repository layout:** `packages/` holds the server, workers, editor and
  libraries; `plugins/` the bundled plugins; `clients/` the API clients;
  `examples/` example templates and plugins; `deploy/` Docker Compose, Helm and
  monitoring.

## Contributing

Bug reports, ideas and pull requests are welcome.
[CONTRIBUTING.md](CONTRIBUTING.md) explains how to run Tamtree from source and
which checks a change has to pass. Contributors accept the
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
