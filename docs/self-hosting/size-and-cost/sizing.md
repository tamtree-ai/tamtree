# Sizing

Choose how much CPU, memory and disk a Tamtree server needs, from measurements, and know when to move to a bigger setup.

!!! info "Before you start"
    For operators choosing a server or setting Kubernetes resource values. Know roughly how many runs you expect at once and per month. About 10 minutes to read.

Every number on this page was produced by `deploy/load/sizing.py` against a real Compose stack, and the command for each is given. Where a number was not measured, the page says so.

!!! warning "These sizes are provisional"
    The measurements come from **one arm64 laptop**, and two planned measurements were not taken (see [What is not measured](#what-is-not-measured)). They are good enough to size a hobby or team server and to set the chart's defaults. They are not good enough to buy hardware for the organisation size. Re-run them on an x86 cloud machine before treating any row as final.

## Pick a size

"Runs at once" means runs in progress at the same moment, not runs per day. Each size is the observed 95th percentile with 50% headroom, rounded to machine sizes that exist.

| Size | Runs at once | vCPU | Memory | Disk | Chart preset |
|---|---|---|---|---|---|
| Hobby | up to 10 | 2 | **4 GB** | 20 GB + growth | `values-small.yaml` |
| Team | up to 50 | 4 | **8 GB** | 40 GB + growth | `values-medium.yaml` |
| Organisation | up to 250 | 8+ | **16 GB+** | 100 GB + growth | `values-large.yaml`, estimated, see below |

These are for Docker Compose. On Kubernetes the `small` preset needs the team size's hardware, because the hobby row was measured without a kubelet, network plugin or control plane sharing the machine; see `deploy/helm/tamtree/README.md` before you choose a preset.

None of these numbers include model or API spend. The measurements used a fake model provider, and model spend is usually the largest line on the bill.

### Machines that fit each size

Updated 2026-07-28 for Hetzner's new prices and for the image becoming available for Arm. [What it costs](costs.md) prices every row.

| Size | Hetzner (Arm) | DigitalOcean | AWS | GCP |
|---|---|---|---|---|
| Hobby | `CAX11`: 2 vCPU / 4 GB | Basic 4 GB | `t4g.medium`: 2 / 4 | `e2-medium`: 2 / 4 |
| Team | `CAX21`: 4 / 8 | Basic 8 GB | `m7g.large`: 2 / 8 † | `e2-standard-2`: 2 / 8 † |
| Organisation | `CAX31`: 8 / 16 | none | a node pool | a node pool |

Choose Arm where it is offered. The published image is built for `linux/arm64` as well as `linux/amd64`, so Arm is fully supported. On Hetzner it now costs about a third of the x86 price for the same vCPU and memory, because the June 2026 price change raised the x86 lines 2.4 to 2.75 times and the Arm line about 1.31 times. On GCP, check that the Arm families (`t2a`, `c4a`) are offered in your region first.

† These have 2 vCPU, not the team size's 4. They are listed because memory, not CPU, is what limits Tamtree (see [How the sizes were worked out](#how-the-sizes-were-worked-out)). On Kubernetes, `m7g.large` is the node size the EKS stack adds to its pool, not the whole deployment.

!!! warning "Hetzner plan names change often"
    `CX22` and `CPX31`, which earlier versions of this page recommended, belong to older lineups, and `deploy/tofu/stacks/hetzner-single-vm` still defaults to `cpx31`. Check what you can order in your region before relying on any name here; this project has no Hetzner account to confirm it with.

### How the sizes were worked out

- **Memory decides the size.** An idle install uses 1.33 GiB, and the app container alone holds about 1.1 GiB before it serves a request. Hobby: 1.4 GiB observed × 1.5 is about 2.1 GiB, plus the operating system and page cache, so 4 GB. Team: 1.8 GiB observed at 50 users × 1.5 is about 2.7 GiB, and 8 GB leaves the page cache room to help.
- **CPU follows measured throughput.** 50 users ran at a 95th percentile of 190 ms on 10 shared vCPUs, so 4 vCPU carries the team size with room to spare. The hobby size never comes near the point where throughput levels off.
- **Disk** = base + (13.7 MB × thousands of runs × how long you keep them). At 10,000 runs a month that is about 137 MB a month, until you turn on prompt capture.
- **The organisation row is estimated, not measured.** The most measured was 200 users on one Docker host, and 250 runs at once is past where the all-in-one setup stopped getting faster. That size belongs on the `scale` overlay or Kubernetes, and neither was measured. Test it before you buy.

**On Kubernetes, also size each node's temporary disk.** The code package cache sits in `/tmp/tamtree-packages` (change it with `TAMTREE_PKG_CACHE`) and holds up to 250 MB per package set (`TAMTREE_CODE_PKG_SET_MAX_MB`). In the chart `/tmp` is an `emptyDir` with no size limit. Allow 250 MB × the number of package sets in use at once, or a pod can fill the node's disk and be evicted.

## The test machine

| | |
|---|---|
| Host | Apple M5, 10 cores, 32 GB, macOS (`arm64`) |
| Docker | Desktop 29.6.1, Compose 5.3.0 |
| Docker VM | **10 vCPU, 7.75 GiB RAM** (8.32 GB) |
| Image | `tamtree:local`, stock build, **no plugins installed** |
| Other load | **5 other containers** (a separate `tamtree-dev` stack) shared the VM throughout |

The sizes map an **arm64** measurement onto **x86** cloud machines, so treat the machine suggestions as a starting point. The VM was shared, so every throughput number is a minimum: a quiet machine does better.

## Run the measurements yourself

```sh
# flagship 4-container shape
uv run --with locust --with httpx python deploy/load/sizing.py --shape all-in-one

# six-service split on one Docker host
uv run --with locust --with httpx python deploy/load/sizing.py --shape scale
```

Each run writes `deploy/load/results/sizing-<shape>-<timestamp>.json` and saves after every phase, so an interrupted run keeps what it already measured. The load comes from `deploy/load/locustfile.py`, the same file the acceptance test uses, with `TAMTREE_LOAD_SIZING_OUT` set. The acceptance test's limits and exit code are unchanged.

## Measured: start-up and idle memory

| Measurement | Value | Notes |
|---|---|---|
| **Cold start**: `docker compose up` to the first `200` from `/healthz` | **15.1 to 15.4 s** | 4 boots in a row; includes creating the containers and both setup jobs (`migrate`, `provision-roles`) |
| Idle memory: `tamtree` (all-in-one) | **1107 MiB** | one container running the API, webhook, runs worker and system worker |
| Idle memory: Postgres | 144 MiB | |
| Idle memory: Temporal | 103 MiB | |
| Idle memory: Redis | 9 MiB | |
| **Idle total, 4 containers** | **about 1.33 GiB** | the minimum for any install of this kind |

A cold start of 15 s is inside the 20 s limit that would have meant splitting Tamtree into one image per role, so the single image with several roles stays. This was measured with no plugins installed. Plugins are added when the image is built, so if you install heavy ones, measure again.

### Idle memory per role, on the `scale` overlay

The 1107 MiB above is one container running four roles, so it is the wrong number for sizing a Kubernetes Deployment. Starting the six-container `scale` overlay and reading each container at rest gives the figure per role. No load was applied.

| Container | Idle memory |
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

**Every application role uses about 265 MiB at rest**, whatever it does. That is the Python interpreter, the SDK, the node registry and the Temporal client, paid once per process. Splitting roles lets you scale each one on its own, but it uses more memory at idle than the all-in-one container, not less.

The `api` role alone idles at 264 MiB, so its 1 GiB limit leaves plenty of room. What needed fixing were the memory requests, which sat at or below each role's idle use; see [Kubernetes resource values](#kubernetes-resource-values).

### Measured: a long-running install

The figures above come from fresh installs. A hosted Hobby box (2 vCPU / 3.8 GB, all-in-one compose) measured on 2026-10-31 after 25 days of uptime looked different:

| Container | Fresh install | After 25 days | Notes |
|---|---|---|---|
| Temporal | 103 MiB | **~600 MiB** | At a 640m cap it hit its limit 74,000 times and had ~280 MiB swapped out |
| `tamtree` (all four roles) | 1107 MiB | 1.28 GiB, peak 1.45 GiB | Each role now starts at about 325 MiB, ~60 MiB more than the per-role table above; after hours of work they were only 20 to 45 MiB above that |
| Postgres | 144 MiB | ~240 MiB plus page cache | Process memory and 128 MiB `shared_buffers` come to ~205 MiB; the rest of its cgroup is file cache the kernel can drop |

**Size Temporal for the long run, not for idle.** Even on an install with almost no customer runs, Tamtree's system schedules start about 4,500 short workflows a day. Two app-platform sweeps are most of it: the build sweep every 30 s (`TAMTREE_APP_BUILD_INTERVAL_S`) and the runtime reconcile every 60 s (`TAMTREE_APP_RUNTIME_HEALTH_INTERVAL_S`). With the default 72-hour retention, Temporal carries about 13,000 completed executions at any time. Temporal's memory settles well above its idle figure, so give it 1 GiB on every band.

On a 4 GB box the tested limits are `TAMTREE_MEM_LIMIT=1792m`, `POSTGRES_MEM_LIMIT=512m` and `TEMPORAL_MEM_LIMIT=1g`. Trim Postgres rather than Temporal: at this size Postgres needs ~205 MiB plus whatever page cache it can get, and losing some cache costs a few disk reads, while a Temporal that keeps hitting its cap swaps.

## Measured: throughput and response time

The load is the acceptance test's mix: 2 webhook users for every chat user, with a fake model so the numbers measure Tamtree and not a model provider. Each step ran for 90 s; the 95th percentile (p95) is for accepting a request.

| Users | p50 | **p95** | Requests/s | Requests | Failures | App container memory (p95) |
|---:|---:|---:|---:|---:|---:|---:|
| 25 | 13 ms | **33 ms** | 60 | 5 365 | 0 | 1411 MiB |
| 50 | 17 ms | **190 ms** | 109 | 9 811 | 0 | 1480 MiB |
| 100 | 170 ms | **400 ms** | 159 | 14 313 | 0 | 1557 MiB |
| 150 | 280 ms | **570 to 600 ms** | 195 to 203 | 17 539 | 0 | 1624 MiB |
| 200 | 500 ms | **1000 ms** | 193 | 17 352 | 0 | 1697 MiB |

What the table shows:

- **Throughput stops growing at about 150 users.** Requests per second went 60, 109, 159, 195, each step adding less, and 200 users managed slightly fewer (193) than 150. Beyond that point, more users only wait longer.
- **Response time is what gets worse,** and it does so gradually: p95 roughly doubles per step, with no sudden jump. There were no failures at any level, including past that point.
- **Memory grows slowly under load:** 1411 to 1697 MiB while the number of users rose eight times. Memory is mostly a fixed cost here.

Over the whole load phase the stack completed **54,075 runs** in about 450 s, roughly **7,200 runs a minute**, or **about 720 runs a minute per vCPU** on 10 shared vCPUs. That is an average across all the steps, including the saturated ones.

## Measured: growth per 1,000 runs

Measured as the change in `pg_database_size` and `du` across 54,075 real runs.

| What grows | Per 1,000 runs |
|---|---|
| **Temporal database** | **5.76 MB** |
| Object store (`file://`) | 5.98 MB |
| App database | 1.96 MB |
| ↳ of which `run_events` | 0.59 MB (859 rows) |
| `run_steps` | 247 rows |
| **Total per 1,000 runs** | **about 13.7 MB** |

Temporal's database grows faster than Tamtree's own, and it is the one most operators forget to plan for. Give it at least as much room as the app database, and make sure your backups include it (see [Backup and restore](../keep-it-running/backup-restore.md)).

Two caveats:

- These were measured with **prompt capture off**, the default. Turning it on adds one `run_events` row and a stored object of up to 256 KB for every model call, which would outweigh everything in the table.
- The row counts are lower than expected. Two-step pipelines alone should produce closer to 2,000 step rows per 1,000 runs, not 247. The byte figures are reliable; find out where the rows go before you scale the row counts up to workflows with more steps.

## Leave this setup when…

The sizes tell you what to buy. These signals tell you when your setup itself has stopped fitting, and the answer is usually to move to another setup, not to buy a bigger machine. Each threshold below was measured. [Which shape am I?](costs.md#which-shape-am-i) has the same logic as a chart.

### Leave the all-in-one container when…

| Signal | Threshold | Why |
|---|---|---|
| Users at once, sustained | **about 150** | Measured: 150 users did 195 requests/s and **200 users did 193**. Past this point, more users only wait longer. |
| p95 for accepting a request | **about 600 ms** | The last measured point before the curve gets steep: 570 to 600 ms at 150 users became 1000 ms at 200, against a 1500 ms limit. |
| You want to scale one role on its own | any | Splitting is the only way to add workers without also paying for more `api`. |

Errors are not a signal. There were none at any level measured, even well past saturation. Tamtree slows down under load and does not drop work, so if you wait for errors, you wait far too long.

### Leave one server when…

| Signal | Threshold | Why |
|---|---|---|
| More users than the split setup carries | about 150+, sustained | Measurement stopped at one Docker host. Beyond it, every number is an estimate. |
| Losing the server is unacceptable | any | One server is a single point of failure. Only a second machine fixes that. |
| Worker demand comes in bursts | any | On Kubernetes, KEDA adds workers when Temporal's queue grows. Compose has nothing like it. |
| Memory | more than about 8 GB in use | Idle is 1.33 GiB and load adds little. If you are near 8 GB, look at heavy plugins and prompt capture first. |

### Reasons that do not justify leaving one server

- **Many runs.** Growth is 13.7 MB per 1,000 runs; disk does not force the move.
- **More workers.** Each role uses about 265 MiB at rest, so a few more worker processes fit in the team size.
- **Kubernetes seems more serious.** The checked minimum on EKS is about $288 a month, against about €13 for the Hetzner team size, and the control plane plus one NAT gateway cost almost as much as the machines running Tamtree. [What it costs](costs.md) has the full bill.

## Kubernetes resource values

The chart's `values.yaml` requests and limits were first written before anything was measured. They now come from the idle figures above, using one rule: **the memory request is at least the measured idle use, plus a margin.** A pod using more than its request at idle is among the first evicted when the node runs short of memory. The limits hold the headroom for load.

| Service | Was | Measured idle | Now | Why |
|---|---|---|---|---|
| `api` | 256 Mi / 1 Gi | **264 MiB** | **384 Mi** / 1 Gi | The request was below idle use; the limit was fine |
| `webhook` | 128 Mi / 512 Mi | **263 MiB** | **320 Mi** / **768 Mi** | The request was half what it needed: the webhook role is a full application process |
| `worker` (default) | 512 Mi / 2 Gi | **262 MiB** | unchanged | Already well above idle |
| `worker` (crew) | 1 Gi / 4 Gi | 262 MiB for a bare worker | unchanged | Also holds model clients and crew state; not measured under crew load |
| `worker` (system) | 512 Mi / 2 Gi | **269 MiB** | unchanged | The highest idle of the four, because it polls every runs queue as well as its own |
| Postgres | 256 Mi request | **139 MiB** | unchanged | A reasonable minimum, with room for `shared_buffers` |
| Temporal | 256 Mi request | **124 MiB** | unchanged | Fine |
| Redis | 64 Mi request | **9 MiB** | unchanged | More than needed, and harmless |

The three presets map the sizes onto chart values: `values-small.yaml` (hobby), `values-medium.yaml` (team) and `values-large.yaml` (organisation). Read `deploy/helm/tamtree/README.md` before choosing one.

The limits are still judgements. No role's memory has been measured under load on its own; each limit is scaled from how the all-in-one container behaved (1107 to 1697 MiB as users rose eight times).

## Database connections

Every Tamtree process keeps its own pool of Postgres connections, so the total grows with the number of processes. Work out the total before you add API replicas or worker pools, and keep it under Postgres `max_connections` (100 by default), with room for backups, migrations and your own `psql` sessions.

Each pool holds `TAMTREE_DB_POOL_SIZE` connections (default 5) and may open `TAMTREE_DB_MAX_OVERFLOW` more under load (default 10). A request that finds the pool full waits `TAMTREE_DB_POOL_TIMEOUT_S` seconds (default 30) and then fails.

| Process | Connections at most |
|---|---|
| API or webhook replica | size + overflow, for requests (15 by default), plus a few for start-up |
| Worker replica | size + overflow (15), plus 4 for crew conversation state, plus 1 or 2 for guardrails and error reports |
| Temporal (Compose) | its own pool, against its own two databases on the same server |

So the defaults on one server (one all-in-one container and Temporal) need about 45, and a Kubernetes install with two API replicas, two webhook replicas and three worker pools needs about 7 × 20 = 140, which is more than the default `max_connections`. Either raise `max_connections`, lower the pool size, or put PgBouncer in front of Postgres in transaction mode. Tamtree sets each request's workspace with a transaction-local setting, so transaction pooling is safe.

### Activities per worker

A worker runs at most `TAMTREE_WORKER_MAX_CONCURRENT_ACTIVITIES` activities at once on each task queue. Left at 0, it is twice the pool (size + overflow), which is 30 by default. Before this was a setting, Temporal's own default of 100 per queue applied, and a worker serving five queues could start hundreds of activities against 15 connections; under a burst they waited out the pool timeout and failed. If you raise the pool, the activity limit follows. Set it on its own only when your workers spend most of their time waiting on models rather than the database.

## What is not measured

1. **The six-container `scale` overlay under load.** Its idle memory per role is measured, and the chart's requests come from it. How each role behaves under sustained load is not, so every per-role limit is still a judgement. `--shape scale` is ready to run.
2. **The p95 limit.** p95 was still 1000 ms at 200 users against a 1500 ms limit, so the point where it is exceeded lies above the range tested. The saturation point (about 150 users) is measured; the limit is not.
3. **Package cache disk** with a realistic set of code packages. The 250 MB per set is the configured maximum; real use has not been observed.
4. **The cost of listing the object store** during the daily `tamtree-binary-gc` clean-up. It grows with the bucket and matters for storage priced per request.
5. **Cold start on x86**, and every other number on x86.

Items 1 and 2 need sustained load on hardware that is not a laptop. Everything needed to produce them is committed, one command each.
