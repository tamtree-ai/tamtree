# Monitoring

Get metrics, dashboards and alerts from a Tamtree deployment: on one server with Docker Compose, or on Kubernetes with a Prometheus Operator you already run.

!!! info "Before you start"
    For operators running Tamtree in production. On one server you need SSH access to it; on Kubernetes you need kube-prometheus-stack, or another Prometheus Operator, already installed. About 15 minutes.

Metrics and alerts tell you whether Tamtree is up and how well runs are going. To find out why one particular run was slow, use traces and the run page instead: see [Sending traces to another platform](tracing.md) and [Watching your workflows run](../../user-guide/runs/watching-runs.md).

## On one server

```sh
cd deploy/docker
export COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml
docker compose --profile monitoring up -d
```

This starts Prometheus, Grafana, and exporters for Postgres and Redis. Grafana listens on port 3000, and Prometheus on port 9090. Sign in to Grafana as `admin`, with the password in `secrets/grafana_password.txt`. Both listen on 127.0.0.1 only, so reach them through an SSH tunnel:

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

Tamtree's metrics library keeps its numbers separately in each process, and the API's `/metrics` endpoint shows only what the API itself counted. Runs, run duration, steps, tokens and cost are recorded when a run or step finishes, which happens mostly in the workers. The worker has no web server of its own: it serves its metrics only when `TAMTREE_METRICS_PORT` (Compose) or `config.metricsPort` (Helm) is set to a port. Both default to `0`, which means off.

| Setup | Worker metrics |
|---|---|
| Kubernetes | Set `config.metricsPort: 9100`, as in the values above. Each role runs in its own pod, and the chart then adds a PodMonitor that collects from the workers. |
| Compose, all-in-one (`tamtree all`) | Not available. Leave `TAMTREE_METRICS_PORT` at `0`. |
| Compose with the `scale` overlay | Set `TAMTREE_METRICS_PORT=9100`, and add one Prometheus target per worker service in `deploy/monitoring/prometheus.yml`. |

!!! warning "Do not set `TAMTREE_METRICS_PORT` on the all-in-one setup"
    `tamtree all` runs the API and the workers in one container, sharing one network. With a metrics port set, the API takes the port first and every worker then fails with `Address already in use` and restarts forever. The container still reports healthy, because its health check asks the API, so Tamtree looks fine while running nothing.

On the all-in-one setup, then, **the overview dashboard's run, duration, step, token and cost panels stay empty**, and the two alerts built on them, `TamtreeRunFailureRatioHigh` and `TamtreeRunLatencyDegraded`, cannot fire. An empty panel looks the same as a quiet system. If you need these numbers, move to the [`scale` overlay](../index.md#setups) or to Kubernetes.

## What raises an alert

Nine alert rules come with Tamtree. Each has a `summary` and a `runbook` note saying what to do next.

| Alert | Fires when |
|---|---|
| `TamtreeApiDown` | the API has been unreachable for 2 minutes |
| `TamtreeRunFailureRatioHigh` | more than 25% of runs have failed for 10 minutes |
| `TamtreeRunLatencyDegraded` | the 95th percentile run takes more than 5 minutes, for 15 minutes |
| `TamtreeTraceExportFailing` | more than 10% of trace batches fail to send |
| `TamtreeSoftFailuresSustained` | a failure Tamtree deliberately carries on through has kept happening at one place for 15 minutes. The `site` label says where: `audit.*` and `money.*` mean audit or cost rows are going missing, and `limits.*` mean Redis is unreachable, so each process enforces its limits alone |
| `PostgresDatabaseLarge` | the Postgres databases total more than 20 GB |
| `PostgresConnectionsNearMax` | Postgres is above 80% of `max_connections` |
| `RedisMemoryNearLimit` | Redis is above 85% of its memory limit |
| `TemporalDown` | Temporal has been unreachable for 5 minutes |

The two run alerts need the workers' metrics; see [Metrics are kept per process](#metrics-are-kept-per-process).

Three things you might expect are not alerted on. There are no rules for them at all, because a rule that can never fire would look like coverage.

| Not alerted | Why | What to do instead |
|---|---|---|
| Upcoming monthly partitions | The Postgres exporter included (v0.20) no longer supports custom queries, so the number cannot reach Prometheus | Tamtree creates partitions on a daily schedule; check it is keeping up with the query in [Running on one server](../choose-a-setup/one-server.md#check-the-monthly-partitions) |
| How recent the last backup is | `backup.sh` writes the time of each successful backup to `/var/backups/tamtree/last_success` in the `backup-staging` volume, and turning a file into a metric needs node_exporter's textfile collector, which is not included | check `docker compose logs backup` after each night's run, or alert on that file's age with your own tooling |
| Temporal task backlog | The Temporal version included does not publish the queue-wait metric under the name the rule would need | `TemporalDown` covers an outage |

## Nothing leaves the server

Prometheus has no `remote_write`. Grafana's usage reporting, update checks and news feed are turned off, as is anonymous access, and the admin password is read from a file so it never appears in an environment variable. To send metrics to a vendor, set that up yourself.
