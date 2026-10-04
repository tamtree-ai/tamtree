# Monitoring

Getting metrics, dashboards and alerts out of a Tamtree deployment — on one
server with Compose, or on Kubernetes with a Prometheus Operator you already
run.

**Scope: metrics and alerting.** Tracing is a separate story with its own guide
([Watching your workflows run](../../user-guide/runs/watching-runs.md)) and its own compose file.
The two run side by side and answer different questions:

| Question | Where to look |
|---|---|
| Is it up? How fast? How many failures? | here |
| Why was *this particular run* slow? | traces, and the run detail view |

## On one server

```sh
cd deploy/docker
export COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml
docker compose --profile monitoring up -d
```

That brings up Prometheus, Grafana, and exporters for Postgres and Redis.
Grafana is on `http://localhost:3000` with the password in
`secrets/grafana_password.txt`; Prometheus is on `:9090`. **Both bind to
127.0.0.1** — reach them over an SSH tunnel:

```sh
ssh -L 3000:localhost:3000 -L 9090:localhost:9090 you@your-server
```

Dashboards and datasources are provisioned, so there is nothing to click before
it is useful. Two dashboards ship: **Tamtree — overview** (runs, failures,
latency percentiles, tokens, spend) and **Tamtree — infrastructure** (target
health, database size and connections, Redis).

### Logs, optionally

```sh
docker compose --profile monitoring --profile logs up -d
```

Adds Loki and Promtail, reading the same rotated json-file logs the production
overlay already caps. It is a separate profile because most single-VM operators
do not need it — `docker compose logs` covers a lot — and because it keeps both
the memory footprint and the AGPL surface smaller by default.

### A licence note, because it is a choice you inherit

**Grafana, Loki and Promtail are AGPL-3.0.** They run as separate processes from
upstream images; Tamtree neither links nor redistributes them, so nothing here
affects Tamtree's own licence or yours.

If your organisation bans AGPL software outright, skip those services and keep
Prometheus. The alert rules are plain Prometheus rules and the dashboards are
ordinary Grafana JSON — import them into an existing Grafana unchanged. Nothing
in the metrics story depends on shipping Grafana.

## On Kubernetes

The chart **integrates with kube-prometheus-stack rather than bundling a
monitoring stack**. A chart that ships its own Prometheus fights the one the
cluster already has.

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

Both toggles are additionally gated on the Prometheus Operator CRDs existing, so
turning them on cannot break an install on a cluster without the operator — you
get no monitors rather than a failed release.

The PrometheusRule embeds the same rules the Compose profile uses. They live
once in `deploy/monitoring/alerts/` and are mirrored into the chart because Helm
cannot read outside its own directory; `make monitoring-sync-check` fails if the
two ever drift.

Dashboards are not templated into the chart — import the JSON from
`deploy/monitoring/dashboards/` into your existing Grafana, which is almost
certainly managed separately from this application.

## The thing that surprises people: metrics are per process

`prometheus_client` keeps its registry **per process**, and `tamtree all`
supervises the api and the workers as separate processes. So the api's
`/metrics` carries only what the api itself recorded.

Consequence: **run, step and token counters are incremented in the worker and do
not appear on the api endpoint.** The worker has no HTTP server of its own, so
it serves metrics only when `TAMTREE_METRICS_PORT` (Compose) or
`config.metricsPort` (Helm) is non-zero. Both shapes now set it and scrape the
worker as a second target.

!!! warning "Known gap: some counters were not observed even after that"
    After enabling the worker endpoint and completing a successful run,
    `tamtree_runs_total`, `tamtree_steps_total` and `tamtree_tokens_total` were
    still absent from both endpoints. A labelled counter does not exist in the
    exposition format until its first increment, so either the increment happens
    in a process neither target covers or it needs a fix in the application.

    Until that is resolved, **the overview dashboard's run-count, step and token
    panels may read empty on a working system.** `pg_*`, `redis_*`, `up`,
    run-duration and cost metrics were all observed working. This is tracked as
    a follow-up, and is recorded rather than hidden because an empty panel on a
    monitoring dashboard looks exactly like a quiet system.

## What is alerted on, and what is not

Eight rules ship, covering API availability, run failure ratio, run latency,
trace-export failures, Postgres size and connections, Redis memory, and Temporal
availability. Every one carries a `summary` and a `runbook` annotation, because
an alert without a next action is just a notification.

**Three things you might reasonably expect are not alerted on**, and they are
absent rather than inert — an alert that can never fire reads as coverage:

| Not covered | Why | Stand-in |
|---|---|---|
| Partition runway | The SQL works, but `postgres_exporter` v0.20 no longer loads custom queries, so there is no path into Prometheus | the manual check in [Running on one server](../choose-a-setup/one-server.md#check-the-monthly-partitions) |
| Backup freshness | `backup.sh` writes a marker file; turning a file into a metric needs node_exporter's textfile collector, not shipped | check the backup container's logs |
| Temporal queue backlog | This server version does not expose `schedule_to_start` under the expected name | `TemporalDown` covers the outage case |

The partition one matters most: nothing creates future partitions, and when the
newest expires, trace rows are dropped silently while runs keep succeeding.
Until it is alertable, run the manual check quarterly and at every upgrade.

## Nothing leaves the machine

No `remote_write`. Grafana's analytics, update checks and news feed are off,
anonymous access is off, and the admin password comes from a file rather than an
environment variable. If you want metrics shipped to a vendor, add it
deliberately — it is not the default and will not become one.
