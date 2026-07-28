# Sizing

What Tamtree actually costs in CPU, memory and disk — measured, not guessed.

Every number on this page came from `deploy/load/sizing.py` against a real Compose stack, and
each one names the command that produced it. Where a number is missing, this page says so rather
than filling the gap with an estimate.

!!! warning "These bands are provisional"
    The measurements below come from **one arm64 laptop**, and two of the planned measurements
    were not taken (see [What is not measured](#what-is-not-measured)). They are good enough to
    size a hobby or team deployment and to replace the chart's guessed defaults. They are **not**
    good enough to price hardware at the org band or to make a purchasing decision. Re-run on an
    x86 cloud instance before treating any row as final.

## Reference machine

Sizing figures without their hardware are folklore, so here is the box:

| | |
|---|---|
| Host | Apple M5, 10 cores, 32 GB, macOS (`arm64`) |
| Docker | Desktop 29.6.1, Compose 5.3.0 |
| Docker VM | **10 vCPU, 7.75 GiB RAM** (8.32 GB) |
| Image | `tamtree:local`, stock build, **empty plugin set** |
| Contention | **5 foreign containers** (a separate `tamtree-dev` stack) shared the VM throughout |

Two consequences worth stating plainly. The bands map onto **x86** cloud instances from an
**arm64** measurement, so treat instance suggestions as a starting point. And because the box was
shared, every throughput number is a **floor** — a quiet machine will do better, not worse.

## How to reproduce

```sh
# flagship 4-container shape
uv run --with locust --with httpx python deploy/load/sizing.py --shape all-in-one

# six-service split on one Docker host
uv run --with locust --with httpx python deploy/load/sizing.py --shape scale
```

Each run writes `deploy/load/results/sizing-<shape>-<timestamp>.json` and checkpoints after every
phase, so an interrupted run keeps whatever it had already measured. The load itself is the
existing `deploy/load/locustfile.py` — the same file the acceptance gate uses, with
`TAMTREE_LOAD_SIZING_OUT` set. The gate's budget and exit code are untouched.

## Measured: startup and idle

| Measurement | Value | Notes |
|---|---|---|
| **Cold start** — `docker compose up` → first `200` from `/healthz` | **15.1–15.4 s** | 4 consecutive boots; includes image create and both init jobs (`migrate`, `provision-roles`) |
| Idle RSS — `tamtree` (all-in-one) | **1107 MiB** | one container running api + webhook + runs worker + system worker |
| Idle RSS — Postgres | 144 MiB | |
| Idle RSS — Temporal | 103 MiB | |
| Idle RSS — Redis | 9 MiB | |
| **Idle total, 4-container shape** | **≈ 1.33 GiB** | the floor for *any* deployment of this shape |

The 15 s cold start is comfortably inside the 20 s threshold that would have forced a move to
per-service images, so the single multi-role image stands. Measured on the stock image with an
empty plugin set — the build-time third-party-plugin stage makes this operator-variable, and an
operator who installs heavy plugins should re-measure.

### Per-service idle, measured on the `scale` overlay

The 1107 MiB above is **one container running four roles**, which is the wrong number to size a
Kubernetes Deployment with. Booting the six-container `scale` overlay and reading each container
at rest gives the per-role figure directly — no load applied, so this is a boot-and-probe rather
than a load run:

| Container | Idle RSS |
|---|---|
| `api` | **264 MiB** |
| `webhook` | **263 MiB** |
| `worker-runs` | **262 MiB** |
| `worker-system` | **269 MiB** |
| `postgres` | 139 MiB |
| `temporal` | 124 MiB |
| `redis` | 9 MiB |

```sh
docker compose -f docker-compose.yml -f docker-compose.scale.yml up -d
# wait for a 200 from /api/health, then let it settle ~90 s
docker stats --no-stream --format '{{.Name}}\t{{.MemUsage}}'
```

The headline: **every application role costs about the same ~265 MiB at rest**, whatever it does.
That is the interpreter, the SDK, the node registry and the Temporal client — a fixed per-process
tax, paid four times over in the split shape. Splitting roles buys independent scaling, not
efficiency; the split shape's idle floor is *higher* than the all-in-one's, not lower.

This **corrects an inference in this page's first version**. The `api` role was flagged as needing
more than a 1 GiB limit because the all-in-one container idled at 1107 MiB. It does not — that
container ran four roles. `api` alone idles at 264 MiB, and the 1 GiB limit is generous rather than
tight. What *was* wrong is the request side: `api` requested 256 Mi and `webhook` 128 Mi, both at or
below their own idle. See [Reconciliation](#reconciliation-with-the-helm-chart).

## Measured: throughput and latency

Load mix is the acceptance shape: **2 webhook users : 1 chat user**, FakeModel so the numbers
measure the platform rather than a model vendor. 90 s per step, `p95` of the accept path.

| Users | p50 | **p95** | Requests/s | Requests | Failures | App container RSS (p95) |
|---:|---:|---:|---:|---:|---:|---:|
| 25 | 13 ms | **33 ms** | 60 | 5 365 | 0 | 1411 MiB |
| 50 | 17 ms | **190 ms** | 109 | 9 811 | 0 | 1480 MiB |
| 100 | 170 ms | **400 ms** | 159 | 14 313 | 0 | 1557 MiB |
| 150 | 280 ms | **570–600 ms** | 195–203 | 17 539 | 0 | 1624 MiB |
| 200 | 500 ms | **1000 ms** | 193 | 17 352 | 0 | 1697 MiB |

Read it as three regimes:

- **Throughput saturates at ~150 users.** 60 → 109 → 159 → 195 requests/s is already sublinear,
  and 200 users returns *less* (193) than 150 did. Past that point extra concurrency buys queueing,
  not work.
- **Latency is the thing that degrades**, and it degrades smoothly — p95 roughly doubles per step
  with no cliff. Nothing dropped: **zero failures at every level**, including past saturation.
- **Memory grows gently under load** — 1411 → 1697 MiB across an 8× concurrency increase. Memory
  is a floor cost here, not a scaling cost.

Across the whole load phase the stack executed **54 075 runs** in ~450 s of load — roughly
**7 200 runs/min**, or **≈ 720 runs/min per vCPU** on 10 contended vCPUs. Treat that as an average
across the ramp (including the saturated steps), not a peak.

## Measured: growth per 1 000 runs

Measured as `pg_database_size` and `du` deltas across 54 075 real runs.

| What grows | Per 1 000 runs |
|---|---|
| **Temporal database** | **5.76 MB** |
| Object store (`file://`) | 5.98 MB |
| App database | 1.96 MB |
| ↳ of which `run_events` | 0.59 MB (859 rows) |
| `run_steps` | 247 rows |
| **Total per 1 000 runs** | **≈ 13.7 MB** |

**Temporal is the biggest grower** — larger than the application's own database, and it is the one
most operators forget to plan for. Size the Temporal database at least as generously as the app's.

Two caveats on these figures. They were taken with **prompt capture off** (the default); turning it
on adds one `run_events` row *and* an object of up to 256 KB per model call, which will dominate
everything in this table. And the row counts are lower than a per-run model predicts — 859
`run_events` and 247 `run_steps` rows per 1 000 runs, where two-node pipelines alone should produce
closer to 2 000 step-derived rows. The bytes are trustworthy; understand where the rows go before
extrapolating the row counts to a workload with deeper graphs.

## Bands

Derived from the measurements above with an explicit **headroom policy: observed p95 × 1.5**, and
rounded to instance sizes that exist. "Concurrent runs" means runs in flight, not runs per day.

| Band | Definition | vCPU | RAM | Disk | Example instances |
|---|---|---|---|---|---|
| **Hobby** | ≤ 10 concurrent runs | 2 | **4 GB** | 20 GB + growth | Hetzner CX22, DO Basic 4 GB, `t4g.medium` |
| **Team** | ≤ 50 concurrent runs | 4 | **8 GB** | 40 GB + growth | Hetzner CPX31, DO 8 GB, `m7g.large` |
| **Org** | ≤ 250 concurrent runs | 8+ | **16 GB+** | 100 GB + growth | Hetzner CPX41+, k8s node pool — **extrapolated, see below** |

How each row was derived:

- **RAM is what sizes this product, not CPU.** The idle floor is 1.33 GiB and the app container
  alone holds ~1.1 GiB before serving a request. Hobby: 1.4 GiB observed × 1.5 ≈ 2.1 GiB, plus the
  OS and page cache → 4 GB. Team: 1.8 GiB observed at 50 users × 1.5 ≈ 2.7 GiB → 8 GB gives the
  page cache room to matter.
- **CPU follows measured throughput.** 50 users ran at p95 190 ms on 10 contended vCPUs; 4 vCPU
  carries the team band with headroom. The hobby band never approaches the knee.
- **Disk** = base + (13.7 MB × runs per 1 000 × retention). At 10 000 runs/month that is ~137
  MB/month before retention — small, until prompt capture is enabled.
- **The Org row is extrapolated, not measured.** The largest level measured was 200 users on one
  Docker host, and 250 concurrent runs is past where the all-in-one shape saturated. That band
  belongs on the scale overlay or Kubernetes, and neither was measured. Treat it as a starting
  point that must be validated before purchase.

**Add a per-node ephemeral-disk line for Kubernetes.** The code-package cache defaults to
`/tmp/tamtree-packages` at up to **250 MB per package set** and `/tmp` is an unsized `emptyDir`.
Size it at 250 MB × concurrent package sets, or a pod will evict a node.

**LLM and API spend is not in any of these numbers.** They measure the platform with a fake model
provider. Model spend is usually the largest line on the bill.

## Reconciliation with the Helm chart

The chart's `values.yaml` requests and limits were written before anything was measured. Against
these numbers, several are wrong in the direction that causes `OOMKilled`:

The chart's `values.yaml` requests and limits were written before anything was measured. The
per-service idle numbers above have now replaced them. The rule applied is **memory request ≥
measured idle, with margin** — a pod that idles above its own request is a first-choice eviction
candidate the moment the node comes under pressure, which is the worst possible time to lose it.
Limits carry the load headroom instead.

| Service | Was | Measured idle | Now | Why |
|---|---|---|---|---|
| `api` | 256 Mi / 1 Gi | **264 MiB** | **384 Mi** / 1 Gi | Request sat *below* idle. The limit was never the problem — see the correction above |
| `webhook` | 128 Mi / 512 Mi | **263 MiB** | **320 Mi** / **768 Mi** | Request was off by 2×: the webhook role is a full application process, not a thin proxy |
| `worker` (default) | 512 Mi / 2 Gi | **262 MiB** | unchanged | Already clears idle with margin |
| `worker` (crew) | 1 Gi / 4 Gi | 262 MiB for a *bare* worker | unchanged | Holds model clients and crew state on top; unmeasured under crew load |
| `worker` (system) | 512 Mi / 2 Gi | **269 MiB** | unchanged | Highest idle of the four — it polls every runs queue as well as its own namespace |
| Postgres | 256 Mi request | **139 MiB** | unchanged | Reasonable floor; wants the room for shared_buffers |
| Temporal | 256 Mi request | **124 MiB** | unchanged | Fine |
| Redis | 64 Mi request | **9 MiB** | unchanged | Generous, harmless |

Three preset files map the bands onto chart values —
`values-small.yaml` (hobby), `values-medium.yaml` (team), `values-large.yaml` (org). Read
`deploy/helm/tamtree/README.md` before choosing one; in particular, the **Kubernetes small preset
needs the team band's hardware**, because the hobby row above was measured against Compose, which
carries no kubelet, CNI or control plane.

**Still unvalidated:** per-service memory *under load*. Every limit in the table is a headroom
judgement scaled from the all-in-one container's behaviour (1107 → 1697 MiB across an 8×
concurrency increase), not an observation of that role under load.

## What is not measured

Stated plainly, because a gap that is not named becomes an assumption:

1. **The six-service `scale` overlay under load** — its *idle* per-service memory is now measured
   (above), which is what the chart's requests are derived from. What is still missing is each
   role's behaviour under sustained load, so every per-service **limit** remains a headroom
   judgement rather than an observation. `--shape scale` exists and is ready to run.
2. **The p95 latency knee** — not found. p95 was still 1000 ms at 200 users against a 1500 ms
   budget, so the breach point is *above* the range searched. The saturation point (~150 users) is
   measured; the budget-breach point is not.
3. **Code-package cache disk** under a realistic package set — the 250 MB/set figure is the
   configured ceiling, not an observation.
4. **Object-store LIST cost** of the daily `tamtree-binary-gc` sweep, which scales with bucket size
   and matters for per-request-priced object stores.
5. **Cold start on x86**, and everything else on x86.

Items 1 and 2 need sustained load on hardware that is not a laptop. Everything needed to produce
them is committed — one command each.
