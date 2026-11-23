# Monitoring assets

Metrics and alerting for the single-server shape. Consumed by the Compose
`monitoring` profile today; the Helm chart will consume the same dashboards and
rules through ServiceMonitor/PrometheusRule (P4.3).

```sh
cd deploy/docker
export COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml
docker compose --profile monitoring up -d
# Grafana  http://localhost:3000  (admin / secrets/grafana_password.txt)
# Prometheus http://localhost:9090
```

Both are bound to `127.0.0.1` — reachable over an SSH tunnel, not from the
internet. Caddy fronts the application, not the monitoring stack.

## Scope: metrics, not traces

This directory is **metrics and alerting only**. Tracing lives in
[`deploy/observability/`](../observability/README.md) — a separate compose file,
separate ports (16686/4318/4317), no overlap with anything here. The two are
complementary and can run at the same time:

| Question | Where |
|---|---|
| Is it up, how fast, how many failures? | here — Prometheus + Grafana |
| Why was *this particular run* slow? | `deploy/observability/` — traces, and the run detail UI |

There is deliberately no second tracing story in this profile.

## Licensing, stated up front

**Grafana is AGPL-3.0.** So are Loki and Promtail in the optional `logs`
profile. They run as separate processes from upstream images — Tamtree neither
links nor redistributes them, so nothing here affects Tamtree's own licence.

If your organisation bans AGPL software outright: skip those services and keep
Prometheus. The dashboards here are ordinary Grafana JSON and import into an
existing Grafana unchanged, and the alert rules are plain Prometheus rules.

Everything else is permissive — Prometheus and postgres_exporter Apache-2.0,
redis_exporter MIT.

## What is here

| File | Purpose |
|---|---|
| `prometheus.yml` | scrape configs: the app, both exporters, Temporal, Prometheus itself |
| `alerts/tamtree.rules.yml` | alert rules, validated by `promtool check rules` in CI |
| `dashboards/*.json` | checked-in dashboards, provisioned read-only into Grafana |
| `grafana/grafana.ini` | D7 posture: telemetry off, update checks off, anonymous off |
| `grafana/provisioning/` | datasource + dashboard providers, so the profile is useful at first boot |
| `postgres-queries.yaml` | the partition-runway query — **not currently wired**, see below |

## D7: nothing leaves the machine

No `remote_write`. Grafana's analytics, update checks and news feed are off.
Anonymous access is off and the admin password comes from a file, not an
environment variable. If you want metrics shipped to a vendor, add it
deliberately — it is not the default and will not become one.

## Which metrics were actually observed

Verified against a running stack rather than assumed from the source, because a
panel reading a metric nothing emits is an empty panel that looks like a healthy
one:

| Metric | Observed live? |
|---|---|
| `pg_*` (2806 series), `redis_*`, `up` | **yes** |
| `tamtree_cost_usd_total`, `tamtree_run_duration_seconds_*` | **yes**, on both the api and worker endpoints |
| `tamtree_runs_total`, `tamtree_steps_total`, `tamtree_tokens_total` | **not yet** — see below |
| `tamtree_trace_export_total` | not yet (needs an exporter configured) |

**Two process-level facts drive this.** `prometheus_client` registries are *per
process*, and `tamtree all` supervises the api and the workers separately — so
the api's `/metrics` carries only what the api recorded. That is why
`TAMTREE_METRICS_PORT` is set in the monitoring wiring and scraped as a second
`tamtree-worker` target; without it the worker's registry is invisible entirely.

Separately, a **labelled** counter does not exist in the exposition format until
its first increment. `tamtree_runs_total{status="succeeded"}` therefore appears
only once a run has completed *in the process being scraped*. After a successful
smoke run neither endpoint had it, which means either the increment happens
somewhere neither target covers, or it needs a code-side look. **Unresolved —
tracked as a P4 follow-up.** Until it is settled, the overview dashboard's
run-count, step and token panels may read empty on a working system.

## Known gaps

Three signals an operator might reasonably expect are **not** covered. They are
listed here rather than shipped as alerts that can never fire, because an
inert alert reads as coverage:

1. **Partition runway.** Nothing creates future partitions, so when the newest
   one expires trace rows are dropped silently while runs keep succeeding. The
   SQL to detect it is in `postgres-queries.yaml` and works (verified: 35 days
   of runway on a fresh instance) — but postgres_exporter v0.20 no longer loads
   custom `queries.yaml`, so there is no path into Prometheus yet. Manual check:
   [Running on one server](https://docs.tamtree.io/self-hosting/choose-a-setup/one-server/#check-partition-coverage).
2. **Backup freshness.** `backup.sh` writes a `last_success` marker, but turning
   a file into a metric needs node_exporter's textfile collector, which this
   profile does not ship.
3. **Temporal queue backlog.** This server version does not expose
   `schedule_to_start` latency under the name the plan assumed. `TemporalDown`
   covers the outage case; sustained backlog is not alerted on.

All three are tracked as P4 follow-ups.
