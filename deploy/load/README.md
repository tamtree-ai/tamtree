# Load smoke (P10.5, WS8)

A [Locust](https://locust.io) load harness that exercises the two hot production
surfaces against a **running** Tamtree instance (Compose or Helm):

- **webhook trigger runs** — `POST /webhook/{path}`
- **chat sessions** — `POST /v1/conversations` + `…/message`

The acceptance shape is **~100 concurrent webhook runs + ~50 chat sessions with
no dropped runs**, a p95 enqueue→start budget, and stable worker memory.

## Run it

Point `--host` at a running instance. The harness self-provisions everything it
needs on start (a fresh workspace, a FakeModel profile + agent, an activated
webhook pipeline, and an activated crew chat flow) — no seeded data, no model
credentials (the crew runs on the deterministic FakeModel).

```sh
# 150 users weighted 2:1 → ~100 webhook + ~50 chat, ramped over 5s, for 3 min.
uv run --with locust locust -f deploy/load/locustfile.py \
  --host http://localhost:8000 --headless -u 150 -r 30 -t 3m
```

Drop `--headless` for the live web UI at http://localhost:8089.

## Pass / fail

On stop the harness prints `LOAD PASS`/`LOAD FAIL` and sets a **non-zero exit
code** (so it gates in CI/scripts) when either:

- **any request failed** — the "no dropped runs" criterion at the HTTP tier; or
- **p95 > budget** — default 1500 ms, override with `TAMTREE_LOAD_P95_MS`.

### The deeper criteria (checked out-of-band)

Locust measures the *accept* path. Two acceptance criteria are server-side and
are read from the instance during/after the run:

- **No dropped runs (end to end):** compare triggered vs terminal runs — the
  `tamtree_runs_total` counter on the API `/metrics`, or `SELECT status,
  count(*) FROM runs GROUP BY status` — every queued run should reach a terminal
  status with none stuck `queued`.
- **Worker memory stable:** watch the worker's `process_resident_memory_bytes`
  on its `TAMTREE_METRICS_PORT` `/metrics` (or `kubectl top pod` for the worker
  pods) across the run — RSS should plateau, not climb monotonically.

## Notes

- Locust is not a project dependency — `uv run --with locust` fetches it into an
  ephemeral environment.
- The webhook flow responds `immediately` (the run is enqueued and executes
  asynchronously on the worker), which is the throughput-oriented shape; the
  harness measures enqueue latency, not end-to-end completion.
- Run against the **Compose** stack (`deploy/docker`) or a **Helm** release
  (port-forward `svc/<release>-tamtree-api`); scale workers (KEDA or
  `--set workers.*.replicas`) to see the queue drain faster.

## Sign-up on the target

The locust setup registers one workspace without an invite. Since SEC7 an instance allows that only for its first account, so run it against a fresh stack, or start the API with `TAMTREE_ALLOW_OPEN_SIGNUP=true` (`make dev` does).
