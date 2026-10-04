# Monitoring

Get metrics, dashboards and alerts from a Tamtree deployment: on one server with Docker Compose, or on Kubernetes with a Prometheus Operator you already run.

!!! info "Before you start"
    For operators running Tamtree in production. On one server you need SSH access to it; on Kubernetes you need kube-prometheus-stack, or another Prometheus Operator, already installed. About 15 minutes.

This page covers metrics and alerts, which answer "is it up, how fast is it, how often does it fail?". To find out why one particular run was slow, use traces and the run page instead: see [Sending traces to another platform](tracing.md) and [Watching your workflows run](../../user-guide/runs/watching-runs.md).

## On one server

```sh
cd deploy/docker
export COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml
docker compose --profile monitoring up -d
```

This starts Prometheus, Grafana, and exporters for Postgres and Redis. Grafana listens on port 3000, with its password in `secrets/grafana_password.txt`, and Prometheus on port 9090. Both listen on 127.0.0.1 only, so reach them through an SSH tunnel:

```sh
ssh -L 3000:localhost:3000 -L 9090:localhost:9090 you@your-server
```

Then open `http://localhost:3000`. The data sources and dashboards are already set up. Two dashboards come with it:

- **Tamtree — overview:** runs, failures, how long runs take, tokens and spend. <!-- docs-lint: quote -->
- **Tamtree — infrastructure:** which targets are up, database size and connections, and Redis. <!-- docs-lint: quote -->

### Logs (optional)

```sh
docker compose --profile monitoring --profile logs up -d
```

This adds Loki and Promtail, which collect the container logs the production setup already rotates. Most single-server operators can skip it, since `docker compose logs` covers a lot, and leaving it off uses less memory and runs fewer AGPL-licensed services.

??? note "Grafana, Loki and Promtail are AGPL-3.0"
    They run as separate processes from their upstream images. Tamtree does not link to them or redistribute them, so they do not affect Tamtree's licence or yours.

    If your organisation does not allow AGPL software, leave those services out and keep Prometheus. The alert rules are plain Prometheus rules and the dashboards are ordinary Grafana JSON, which you can import unchanged into a Grafana you already run.

## On Kubernetes

The chart connects to the kube-prometheus-stack you already run, and does not install a monitoring stack of its own, which would compete with the cluster's. Turn it on in your values:

```yaml
metrics:
  serviceMonitor:
    enabled: true
    # Some kube-prometheus-stack installs only select monitors that carry a
    # release label:
    labels:
      release: kube-prometheus-stack
  prometheusRule:
    enabled: true

config:
  # Required for worker metrics — see below. Without it the ServiceMonitor
  # scrapes the api only and half your counters never appear.
  metricsPort: 9100
```

The chart creates the ServiceMonitor and PrometheusRule only when the cluster has the Prometheus Operator's resource types. On a cluster without the operator you get no monitors, and the install still succeeds.

The PrometheusRule holds the same rules as the Compose setup. They are kept once, in `deploy/monitoring/alerts/`, and copied into the chart because Helm cannot read files outside its own folder; `make monitoring-sync-check` fails if the two copies differ.

The chart does not install the dashboards. Import the JSON from `deploy/monitoring/dashboards/` into the Grafana you already run.

## Metrics are kept per process

Tamtree's metrics library keeps its numbers separately in each process, and `tamtree all` runs the API and the workers as separate processes. The API's `/metrics` endpoint therefore shows only what the API itself counted.

Run, step and token counters are counted in the worker, so they do not appear on the API's endpoint. The worker has no web server of its own and serves metrics only when `TAMTREE_METRICS_PORT` (Compose) or `config.metricsPort` (Helm) is set to a port. Both setups now set it, and Prometheus collects from the worker as a second target.

!!! warning "Some counters may still be missing"
    In testing, after turning on the worker's endpoint and completing a run, `tamtree_runs_total`, `tamtree_steps_total` and `tamtree_tokens_total` still did not appear on either endpoint. A labelled counter appears only after it is first increased, so either they are increased in a process neither target reads, or Tamtree needs a fix.

    Until this is fixed, **the overview dashboard's run, step and token panels may be empty on a system that is working.** The `pg_*`, `redis_*` and `up` metrics, run duration and cost were all seen working. An empty panel looks the same as a quiet system, so keep this in mind when you read the dashboard.

## What raises an alert

Eight alert rules come with Tamtree. Each has a `summary` and a `runbook` note saying what to do next.

| Alert | Fires when |
|---|---|
| `TamtreeApiDown` | the API has been unreachable for 2 minutes |
| `TamtreeRunFailureRatioHigh` | more than 25% of runs have failed for 10 minutes |
| `TamtreeRunLatencyDegraded` | the 95th percentile run takes more than 5 minutes, for 15 minutes |
| `TamtreeTraceExportFailing` | more than 10% of trace batches fail to send |
| `PostgresDatabaseLarge` | the Postgres databases total more than 20 GB |
| `PostgresConnectionsNearMax` | Postgres is above 80% of `max_connections` |
| `RedisMemoryNearLimit` | Redis is above 85% of its memory limit |
| `TemporalDown` | Temporal has been unreachable for 5 minutes |

`TamtreeRunFailureRatioHigh` is calculated from `tamtree_runs_total`, one of the counters that [may be missing](#metrics-are-kept-per-process). While that counter is absent, this alert cannot fire.

Three things you might expect are not alerted on. There are no rules for them at all, because a rule that can never fire would look like coverage.

| Not alerted | Why | What to do instead |
|---|---|---|
| Upcoming monthly partitions | The query works, but `postgres_exporter` v0.20 no longer loads custom queries, so the number cannot reach Prometheus | Tamtree creates partitions on a daily schedule; check it is keeping up with the query in [Running on one server](../choose-a-setup/one-server.md#check-the-monthly-partitions) |
| How recent the last backup is | `backup.sh` writes a marker file, and turning a file into a metric needs node_exporter's textfile collector, which is not included | check the backup container's logs |
| Temporal task backlog | This Temporal version does not publish `schedule_to_start` under the expected name | `TemporalDown` covers an outage |

## Nothing leaves the server

Prometheus has no `remote_write`. Grafana's usage reporting, update checks and news feed are off, anonymous access is off, and the admin password is read from a file so it never appears in an environment variable. To send metrics to a vendor, add that yourself; it is not the default.
