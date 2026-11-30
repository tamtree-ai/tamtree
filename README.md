# Tamtree

**Tamtree** is an agent-first workflow orchestrator. Build durable pipelines
and AI agent crews in a visual editor, keep a person in the loop where it
matters, check every run with guardrails and evaluation gates, and embed the
result in your own product as a widget or an API. Free to self-host, with
nothing capped or locked. Fair source: see [License](#license).

> **Status:** before 1.0. The `/v1` API and plugin contracts change only by
> addition, with a deprecation release before anything is removed; see
> [docs/compatibility.md](docs/compatibility.md). [CHANGELOG.md](CHANGELOG.md)
> lists every change.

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
- **How it works:** [docs/architecture.md](docs/architecture.md), the
  specification, and the decision records in [docs/adr/](docs/adr/).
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
| Everything not listed below (engine, server, editor, AI, nodes, `deploy/`, `docs/`) | [FSL-1.1-ALv2](LICENSE) |
| `packages/plugin-sdk/`, `packages/widget/`, `clients/`, `examples/`, `plugins/`, `schemas/` | Apache-2.0 (a `LICENSE` in each folder) |

The name and logo are trademarks: see [TRADEMARKS.md](TRADEMARKS.md).
Plain-language answers for companies, agencies, plugin authors and embedders:
[Licensing FAQ](https://docs.tamtree.io/get-started/licensing/). Design:
[architecture §8](docs/architecture.md) and
[ADR 0030](docs/adr/0030-fsl-core-apache-perimeter.md).
