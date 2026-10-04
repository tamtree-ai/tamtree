# Sending traces somewhere (operators)

Tamtree exports runs as **OpenTelemetry** traces — one run is one trace: the run,
its steps, and each model call as nested spans, with token counts and cost
attached (GenAI semantic conventions). Any OTLP-compatible backend works, with no
vendor-specific code in Tamtree.

**Nothing is exported until you say so.** With no exporter configured, traces stay
on the machine. That is the default and it is not a fault — Settings →
Observability says as much in those words.

## Try it locally

```sh
docker compose -f deploy/observability/docker-compose.jaeger.yml up -d
```

Then start the API **and** the worker with:

```sh
export OTEL_TRACES_EXPORTER=otlp
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
export OTEL_SERVICE_NAME=tamtree
```

Run a workflow, then open <http://localhost:16686>, pick the `tamtree` service,
and open a trace. You should see the run span as the root with a step span
beneath it per node, and a `gen_ai.chat` span under any step that called a model.

Both processes need the env: the API records the run's terminal span, the worker
records the steps and model calls. Set it on one and you get half a trace.

## Pointing at a real platform

Same mechanism, different endpoint and headers:

| Platform | `OTEL_EXPORTER_OTLP_ENDPOINT` | `OTEL_EXPORTER_OTLP_HEADERS` |
|---|---|---|
| Grafana Tempo / Cloud | your Tempo OTLP URL | `authorization=Basic <instance:token>` |
| Langfuse | `https://<host>/api/public/otel` | `authorization=Basic <base64 pk:sk>` |
| Datadog | your Agent/intake OTLP URL | `dd-api-key=<key>` |
| Honeycomb | `https://api.honeycomb.io` | `x-honeycomb-team=<key>` |

`OTEL_EXPORTER_OTLP_ENDPOINT` is a **base** URL — the `/v1/traces` path is
appended for you. Set `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` instead if your
platform needs an exact URL; it is used verbatim and wins.

Headers are read by the OpenTelemetry SDK directly, so Tamtree never handles or
logs the credential. Settings → Observability shows the endpoint **host only**
for the same reason.

## Prompt text is a second, separate opt-in

Recording prompts (Settings → Observability) keeps them on your machine.
Attaching them to an exported span sends them wherever you pointed the exporter —
a different decision, so it needs a different yes:

```sh
export TAMTREE_OTEL_CONTENT=1
```

Token counts, costs, and timings always export. The words do not, unless you say
so twice.

## Letting workspaces pick their own destination

Everything above points the whole installation at one place. To let each
workspace send its own traces to its own platform instead — useful when
workspaces are separate teams, or separate customers:

```sh
export TAMTREE_WORKSPACE_EXPORT=1      # API and worker
```

This exports nothing on its own. It opens **Settings → Observability → Workspace
connectors** to workspace **admins**, who add a preset (Langfuse, LangSmith,
Datadog, Honeycomb, Grafana Tempo, or plain OTLP), an endpoint, and a credential
from their own credential store. A span reaches a vendor only with all three of:
this flag, an enabled connector, and — on a hosted plan — the
`workspace_observability_export` entitlement.

Unlike the operator path above, Tamtree *does* handle these credentials: they are
envelope-encrypted in the credential store, decrypted only inside exporting
processes, and never returned by an API or written to a log — the connector list
and the audit rows carry the endpoint host only.

Endpoints are checked against the SEC-C1 egress policy when saved **and** when the
exporter is built (DNS can change in between): https outside dev, and never a
private, loopback, link-local, or metadata address. Each connector exports on its
own queue and thread, so one dead collector cannot slow another workspace's
export — or the runs themselves. Config changes reach every process within a
minute.

Your own exporter is untouched by any of this, prompt text included:
`TAMTREE_OTEL_CONTENT` still decides what the operator's collector receives, and a
workspace connector answers separately, per connector, for its own destination.

## Metrics

Every API and worker process serves Prometheus metrics at `/metrics` — runs by
status, step counts, token and cost counters, a run-duration histogram, and
trace-export health (`tamtree_trace_export_total{outcome}`). The worker has no
HTTP server of its own, so it only serves them when `TAMTREE_METRICS_PORT` is set.

## Something else?

A plugin can register another exporter through the `tamtree.telemetry_exporters`
entry-point group, selected the same way: `OTEL_TRACES_EXPORTER=<plugin-name>`.
An unknown name disables tracing with a log line rather than failing the boot.

See [docs/user-guide/runs/watching-runs.md](../../docs/user-guide/runs/watching-runs.md) for what any of this
looks like in the product.
