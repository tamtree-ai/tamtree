# Sending traces to another platform

Send a record of every run to an observability platform you already use, such as Grafana Tempo, Langfuse, Datadog or Jaeger.

!!! info "Before you start"
    For operators who run a Tamtree instance. You need access to the environment variables of the API and worker processes. Tamtree keeps full run records locally without any of this; users see them as described in [Watching your workflows run](../../user-guide/runs/watching-runs.md). Takes about 15 minutes.

## What it is

Tamtree speaks OpenTelemetry, the common standard for traces. Each run exports as one trace: the run, its steps, and each model call as nested parts (spans), with token counts and cost attached, following the GenAI conventions. Any platform that accepts OTLP works, with no code written for a particular vendor: Langfuse, Grafana Tempo, Jaeger, Datadog, Arize Phoenix, Honeycomb and others.

Nothing leaves your servers until you set this up. There is no phone-home of any kind.

```mermaid
flowchart LR
    API["API process<br/>(run's closing span)"] --> O["OTLP endpoint"]
    W["Worker process<br/>(steps, model calls)"] --> O
    O --> P["Your platform<br/>Tempo, Langfuse, Datadog…"]
```

## Export to one platform for the whole instance

Set these environment variables on both the API and the worker processes. Export is configured here, by the operator, because it decides what data leaves your servers.

```sh
# Generic OTLP (works for every platform below)
OTEL_TRACES_EXPORTER=otlp
OTEL_EXPORTER_OTLP_ENDPOINT=https://collector.example.com:4318
OTEL_EXPORTER_OTLP_HEADERS="authorization=Bearer <token>"   # if your platform needs auth
OTEL_SERVICE_NAME=tamtree
```

| Platform | Endpoint | Headers |
|---|---|---|
| Jaeger (local, to try it out) | `http://localhost:4318` | none; see `deploy/observability/docker-compose.jaeger.yml` |
| Grafana Tempo / Cloud | your Tempo OTLP address | `authorization=Basic <instance:token>` |
| Langfuse | `https://<host>/api/public/otel` | `authorization=Basic <base64 pk:sk>` |
| Datadog | your Agent or intake OTLP address | `dd-api-key=<key>` |

`deploy/observability/README.md` has the full list of variables and a local Jaeger to test against. The same recipes appear in the app under **Settings → Observability**.

Things to get right:

- `OTEL_EXPORTER_OTLP_ENDPOINT` is a base address. Tamtree adds `/v1/traces` itself, as the OpenTelemetry standard says, so give it `http://collector:4318`, not `http://collector:4318/v1/traces`. If your platform needs an exact address, set `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` instead; Tamtree uses that one exactly as written, and it wins over the base address.
- Set the variables on both processes. The API records the run's closing span and the worker records the steps and model calls, so setting them on one gives you half a trace.
- Prompt text needs a second yes. Even when a workspace captures prompts, the text of prompts and replies is only added to exported spans if you also set `TAMTREE_OTEL_CONTENT=1`. Token counts, costs and timings always export.
- To check it works, open **Settings → Observability** in the app. It shows the platform and host (never credentials), when the last export happened and whether it succeeded, and a **Send a test trace** button. With nothing set up, it says *Traces stay on this machine until your operator connects a platform*.
- For a platform that does not accept OTLP, a plugin can add another exporter (entry-point group `tamtree.telemetry_exporters`). Select it with `OTEL_TRACES_EXPORTER=<plugin-name>`.

## Metrics

Every API and worker process serves Prometheus metrics at `/metrics`: runs by status, step counts, token and cost counters, a run-duration histogram, and the health of trace export. Point Prometheus or Grafana at it; [Monitoring](monitoring.md) covers dashboards and alerts. The Jaeger compose file in `deploy/observability/` is the quickest full local setup.

## Next

- [Monitoring](monitoring.md) covers metrics dashboards and alerts.
- [Watching your workflows run](../../user-guide/runs/watching-runs.md) shows what users see inside the app.
