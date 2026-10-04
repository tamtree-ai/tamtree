# What it costs

Three worked bills, the traps that move them, and how to tell which shape you
are.

!!! warning "Prices verified **2026-07-28**, and they move"
    Every figure below is a **list price, per month, in the currency the
    provider publishes** — no conversions. Each table says where it came from
    and links the page to check it against.

    Two kinds of row appear here, and the difference matters:

    - **Verified** — read from the provider's own pricing page on 2026-07-28.
    - **⚠️ Not verified** — the page is rendered by JavaScript and could not be
      read. These rows carry a link and no number. They are left blank on
      purpose: a plausible-looking invented price is worse than an obvious gap.

    Hetzner in particular **raised prices on 15 June 2026** — the CPX line by
    roughly 2.4–2.75×. Any Tamtree sizing guidance written before that date is
    stale, including some of this project's own.

!!! danger "Infrastructure is not your biggest bill — model spend is"
    Nothing on this page includes LLM or API spend, and at any real volume that
    dominates everything here. A team-band deployment costs €13/month to run
    and can spend that in an hour of model calls.

    The two are tracked separately on purpose and are never blended in a table
    below. For model spend, use the in-product **budgets and usage ledger**,
    which meter per workspace — infrastructure sizing cannot see it and this
    page will never estimate it.

## The three bills at a glance

| | Budget | Mid | Enterprise |
|---|---|---|---|
| Shape | One VM, Compose | One VM + managed Postgres | Kubernetes |
| Provider | Hetzner | DigitalOcean | AWS EKS |
| Band | hobby → team | team | team → org |
| **Verified floor** | **≈ €13/mo** | **≈ $109/mo** | **≈ $285/mo** |
| Plus unverified | backup storage | Spaces | storage, load balancer, egress |

The enterprise floor is roughly **20× the budget one** for the same workload.
That is not waste — it buys managed failover, a control plane you do not patch,
and horizontal scale. It is worth knowing before you reach for it.

---

## Bill 1 — Budget: Hetzner, one VM

Prices verified 2026-07-28 against [Hetzner Cloud pricing](https://www.hetzner.com/cloud/)
(post-15-June-2026), cross-checked against
[Northflank's breakdown](https://northflank.com/blog/hetzner-cloud-server-price-increases)
and [CostGoat](https://costgoat.com/pricing/hetzner). **Excluding VAT**, Germany
/ Finland regions, 20 TB traffic included.

### Take the Arm machines. They are not a compromise any more.

This is the single biggest lever on this page, and it only became available to
Tamtree in July 2026 — the published image is now built for `linux/arm64` as
well as `linux/amd64`, so Hetzner's Arm line runs it unchanged.

| Plan | vCPU / RAM | Monthly | Same spec on x86 | You save |
|---|---|---|---|---|
| **CAX11** | 2 / 4 GB | **€5.99** | CPX22 €19.49 | 69% |
| **CAX21** | 4 / 8 GB | **€10.49** | CPX32 €35.49 | 70% |
| **CAX31** | 8 / 16 GB | **€20.99** | CPX42 €69.49 | 70% |
| CAX41 | 16 / 32 GB | €40.99 | CPX52 €100.49 | 59% |

The June increase hit CPX by 2.4–2.75× and CAX by only ~1.31×, so what used to
be a modest saving is now roughly **three times the price for the same vCPU and
RAM**. There is no performance argument that survives that gap for this
workload, which is memory-bound rather than single-core-bound.

### The team-band bill

| Line | Choice | Monthly |
|---|---|---|
| Server | CAX21 — 4 vCPU / 8 GB Arm | €10.49 |
| Block storage volume | 40 GB @ €0.0572/GB | €2.29 |
| Egress | 20 TB included | €0.00 |
| IPv4 | included | €0.00 |
| ⚠️ Backup target | Storage Box for restic — [price not verified](https://www.hetzner.com/storage/storage-box/) | — |
| **Verified subtotal** | | **€12.78** |

Snapshots are an alternative backup target at a **verified €0.0143/GB/month** —
40 GB of snapshots is €0.57. They are not a substitute for restic (a snapshot of
a running database is a crash-consistent image, not a backup), but they are
cheap insurance alongside it. See [Backup and restore](../keep-it-running/backup-restore.md).

**Hobby floor:** CAX11 + 20 GB volume = €5.99 + €1.14 = **€7.13/month**. That
is genuinely the whole bill for a working, TLS-terminated, backed-up install.

### What moves this number

| Lever | Effect |
|---|---|
| Arm → x86 | **×3.4** on the server line, for identical vCPU and RAM |
| Band up (CAX21 → CAX31) | +€10.50 |
| Volume size | €0.0572/GB — negligible until the object store grows (see [growth](#storage-growth)) |
| Egress | Free to 20 TB. Realistically free. |
| ⚠️ GPU for local models | A GPU instance is [not offered on Hetzner Cloud](https://www.hetzner.com/dedicated-rootserver/matrix-gpu/); it needs a dedicated root server, priced separately. See the [GPU trap](#trap-8-gpu-for-local-models). |

!!! note "The stack's default predates this"
    `deploy/tofu/stacks/hetzner-single-vm` still defaults to `server_type =
    "cpx31"`, chosen before the June 2026 repricing and before the image was
    multi-arch. On today's prices that is the expensive choice. Set
    `server_type = "cax21"` for the same 4 vCPU / 8 GB.

    The default has deliberately not been changed for you: plan names have
    churned across three Hetzner generations and this repository has no account
    to confirm what is currently orderable in your region. Check, then set it.

---

## Bill 2 — Mid: DigitalOcean, one VM + managed Postgres

Prices verified 2026-07-28 against
[Droplet pricing](https://www.digitalocean.com/pricing/droplets) and
[Managed Database pricing](https://www.digitalocean.com/pricing/managed-databases).
USD.

| Line | Choice | Monthly |
|---|---|---|
| Droplet | 4 vCPU / 8 GB Basic, 160 GB SSD | $48.00 |
| Egress | 5,000 GiB included; inbound always free | $0.00 |
| Managed PostgreSQL | 1 vCPU / 2 GB, single node | $30.45 |
| ⚠️ Spaces (object store + restic target) | [price not verified](https://www.digitalocean.com/pricing/spaces-object-storage) | — |
| **Verified subtotal** | | **$78.45** |

Step the database up to 2 vCPU / 4 GB ($60.90) and the verified subtotal is
**$108.90** — which is the number worth planning against, because 2 GB is tight
once Temporal's two databases share the instance.

### The managed-Postgres decision, priced

`use_managed_pg` moves the app database **and Temporal's two databases** onto
the cluster; they cannot be split across instances on this tier.

| | Bundled container | Managed cluster |
|---|---|---|
| Marginal cost | $0 (shares the droplet) | $30.45–$60.90 |
| Failover | none | automatic |
| Point-in-time recovery | your restic snapshots | provider PITR |
| Who is awake at 3am | you | them |

At $30–60/month against a $48 droplet this roughly doubles the bill, and it is
still usually the right call the moment the deployment stops being an
experiment — because the failure it removes is the one you cannot fix quickly.

### What moves this number

| Lever | Effect |
|---|---|
| `use_managed_pg` | +$30.45 to +$60.90 |
| Standby node | ⚠️ [not verified](https://www.digitalocean.com/pricing/managed-databases) — configured at provisioning |
| Droplet 4 GB → 8 GB | $24.00 → $48.00 |
| `use_spaces_backup` | ⚠️ not verified |
| Egress | 5,000 GiB included on the 8 GB droplet — generous for this workload |

---

## Bill 3 — Enterprise: AWS EKS, medium preset

This prices **what `deploy/tofu/stacks/aws-eks` actually builds** on its
defaults, not a generic cluster. Verified 2026-07-28 against
[EKS pricing](https://aws.amazon.com/eks/pricing/),
[VPC pricing](https://aws.amazon.com/vpc/pricing/) and
[Vantage's instance tables](https://instances.vantage.sh/). USD, US East,
730 hours/month.

| Line | Rate | Monthly |
|---|---|---|
| EKS control plane | $0.10/cluster/hr | $73.00 |
| Nodes — 2 × `m7g.large` (Graviton, 2 vCPU / 8 GiB) | $0.082/hr each | $119.72 |
| RDS `db.t4g.medium`, single-AZ (2 vCPU / 4 GB) | $0.065/hr | $47.45 |
| ElastiCache `cache.t4g.micro` | $0.016/hr | $11.68 |
| NAT gateway × 1 (`ha_nat = false`) | $0.045/hr | $32.85 |
| Public IPv4 × 1 | $0.005/hr | $3.65 |
| ⚠️ RDS gp3 storage, 50 GB | [not verified](https://aws.amazon.com/rds/postgresql/pricing/) | — |
| ⚠️ Network Load Balancer | [not verified](https://aws.amazon.com/elasticloadbalancing/pricing/) | — |
| ⚠️ S3 storage + requests | [not verified](https://aws.amazon.com/s3/pricing/) | — |
| ⚠️ NAT data processing | $0.045/GB **verified**, volume unknown | — |
| **Verified subtotal** | | **$288.35** |

Expect the real invoice to land meaningfully above that once storage, the load
balancer and egress are counted — but the shape is clear, and **the control
plane and NAT gateway together ($105.85) cost more than the compute that runs
the application**. That is the tax you are paying for Kubernetes, and it is
worth being deliberate about.

### What moves this number

| Lever | Default | Effect |
|---|---|---|
| `ha_nat` | off | **+$32.85 per extra NAT gateway** |
| `db_multi_az` | off | **≈ ×2 on $47.45** |
| Node count 2 → 3 | 2 | +$59.86 |
| Graviton → x86 | `m7g.large` | ⚠️ `m6i.large` rate not verified; historically ~+20% |
| `bucket_versioning` | off | Storage for noncurrent versions until the 90-day rule expires them |
| **EKS extended support** | n/a | **$0.10 → $0.60/hr — see [trap 7](#trap-7-the-eks-version-cliff)** |
| `temporal_mode` | `self_hosted` | Pods fit the existing pool; the databases share RDS |

### The GKE column

I verified GKE's **fee structure** but not GCP's compute or database unit
prices, so this is not a like-for-like bill. What is verified, from
[GKE pricing](https://cloud.google.com/kubernetes-engine/pricing), is the part
that most often surprises people:

| | Verified |
|---|---|
| Cluster management fee | **$0.10/cluster/hr — flat**, regardless of zonal, multi-zonal, regional or Autopilot |
| Free tier | **$74.40/month in credits per billing account** |
| Free tier eligibility | **Zonal and Autopilot clusters only** |

So the honest statement about `regional = true` is a two-parter, and the second
half is the one that costs money:

1. The **fee** is identical for zonal and regional clusters.
2. The **free-tier credit is not** — it applies only to zonal and Autopilot. A
   regional cluster therefore pays the full ≈$73/month that a first zonal
   cluster does not.
3. Separately and usually larger: `node_count` is **per zone**, so a regional
   cluster with `node_count = 2` runs **six** nodes across three zones.

!!! info "This corrects something this project wrote a day earlier"
    `deploy/tofu/stacks/gcp-gke` and [terraform.md](../choose-a-setup/infrastructure-as-code.md) originally
    said the regional control plane "costs the same either way — the cluster
    fee is per cluster". That is true of the fee and **incomplete**: the
    zonal-only free tier means a regional cluster does cost ≈$73/month more in
    practice, for the first cluster in a billing account. Both have been
    corrected; this note stays so the change is traceable.

---

## Cost traps

Each row gives the **formula**, because the verdict depends on your numbers.

### Trap 1 — Temporal Cloud vs self-hosting

Verified 2026-07-28 against [Temporal pricing](https://temporal.io/pricing).

```
cloud_monthly = 100                                    # Essentials base, 1M actions included
              + 50 × (billable_actions_M)              # $50/M for the first 5M beyond included
              + 0.042  × active_GB   × 730             # active storage, $/GB-hour
              + 0.00105 × retained_GB × 730            # retained storage, $/GB-hour

billable_actions_M = max(0, (actions_per_run × runs_per_month − 1_000_000) / 1_000_000)
```

Above 5M billable actions the rate tiers down toward $25/M; I could only verify
the two endpoints, so do not extrapolate the middle from this page.

**Worked points**, assuming 10 actions per run — *substitute your own, this is
not measured for Tamtree*:

| Runs/month | Actions | Cloud | Self-host marginal |
|---|---|---|---|
| 100,000 | 1.0M | **$100** (all included) | ≈$60 (one extra node) + ops |
| 350,000 | 3.5M | **$225** | ≈$60 + ops |
| 600,000 | 6.0M | **$350** | ≈$60–120 + ops |

Self-hosting's marginal cost on the EKS stack is genuinely small — the Temporal
server pods fit the node pool you already run and its two databases share the
RDS instance you already pay for. The crossover is therefore **not really about
money**; it is about whether an hour or two a month of your time is worth more
than the difference. Below ~1M actions/month Cloud is $100 and self-hosting is
~$60 plus your attention, which is close enough that either is defensible.

!!! danger "This crossover is academic today"
    **Tamtree cannot connect to Temporal Cloud.** Its Temporal client passes
    neither mTLS nor an API key, and Cloud requires one of them on every
    connection, so both Kubernetes stacks refuse `temporal_mode = "cloud"` at
    plan time. The maths above is here for when that changes — and it is the
    analysis that would justify making the change. See
    [terraform.md](../choose-a-setup/infrastructure-as-code.md) and
    [deployment-review.md](../../contributing/ship-it/deployment-review.md).

### Trap 2 — Managed Postgres vs a container

```
premium = managed_monthly − 0        # the container shares hardware you already have
```

$30.45–$60.90 on DigitalOcean, $47.45 on RDS `db.t4g.medium`. The container's
marginal cost is zero, so this is never a cost decision — it is a decision about
who restores the database at 3am and how much data the restore loses.

The one place it stops being a judgement call: **the Helm chart's bundled
Postgres is a single replica on a PVC.** One node failure is an outage and one
`helm uninstall` is data loss. At the team band and above, managed.

### Trap 3 — NAT gateway

```
monthly = 730 × 0.045 × nat_count  +  0.045 × GB_processed
```

| Configuration | Fixed | + 100 GB | + 1 TB |
|---|---|---|---|
| `ha_nat = false` (default) | $32.85 | $37.35 | $77.85 |
| 2 AZs | $65.70 | $70.20 | $110.70 |
| 3 AZs | $98.55 | $103.05 | $143.55 |

**Data processing can exceed the gateway fee.** Every image pull, every model
API call and every outbound webhook crosses it. A worker fleet calling a model
provider hard is the realistic way to a four-figure NAT bill.

This is why `aws-eks` provisions an **S3 gateway endpoint**: object traffic —
every artefact a run writes — bypasses NAT entirely and the endpoint is free.
It is the rare setting that is both cheaper and faster, which is why there is no
variable for it.

### Trap 4 — Cross-AZ traffic

⚠️ Rate [not verified](https://aws.amazon.com/ec2/pricing/on-demand/) — AWS
charges per GB in **both** directions between AZs, which is easy to forget when
reading a one-way figure.

```
monthly = GB_crossing_AZ × rate × 2
```

This is the quiet argument for the **2-AZ default**. Three AZs is a third more
cross-AZ chatter for a durability improvement most deployments at this size
cannot justify, and the chart's `topologySpread` will happily distribute pods
across every zone you give it.

### Trap 5 — Managed Redis vs a container

```
premium = 11.68 (cache.t4g.micro)  or  memorystore_1GB  −  0
```

Worth stating plainly: **Redis here is a cache and a lock, never a system of
record.** Losing it costs you a cold cache, not data. It was measured idling at
**9 MiB**.

So the honest verdict inverts the Postgres one: at the team band a Redis
container is entirely defensible, and $11.68/month buys you not having to think
about it rather than protection from data loss. Both stacks default to managed
because they are Kubernetes stacks and the marginal cost is small — not because
a container would be wrong.

### Trap 6 — Egress

The structural difference between the tiers, and the one that scales with
success rather than with size.

| Provider | Included | Verified |
|---|---|---|
| Hetzner | **20 TB/month** | ✅ |
| DigitalOcean (8 GB droplet) | **5,000 GiB/month**, inbound free | ✅ |
| AWS | Free tier then per-GB | ⚠️ [not verified](https://aws.amazon.com/ec2/pricing/on-demand/) |
| GCP | Per-GB by destination | ⚠️ [not verified](https://cloud.google.com/vpc/network-pricing) |

Tamtree is more egress-hungry than most CRUD applications: **SSE run streams
hold a connection open for the life of a run**, and outbound webhooks leave the
network on every fire. If your workload is webhook- or stream-heavy, the
hyperscaler bill has a line the Hetzner bill simply does not.

### Trap 7 — The EKS version cliff

Verified: **$0.10/cluster/hr** during standard support, **$0.60/cluster/hr**
during extended support — the 12 months after a Kubernetes version's first 14.

```
$73/month  →  $438/month     # for doing nothing
```

A **6× increase triggered by a calendar**, not by usage. It is the most
expensive thing on this page that you can avoid entirely by upgrading
`kubernetes_version` once a year. Put it in a calendar.

### Trap 8 — GPU for local models

⚠️ GPU pricing not verified for any provider.

```
break_even_tokens = gpu_monthly / api_price_per_token
```

The comparison that matters is GPU instance cost against what the same tokens
would cost from an API at your volume — and the answer is almost always the API
until utilisation is high and steady, because a GPU bills whether or not a run
is in flight while an API bills per token. Local models earn their keep on
privacy and latency requirements far more often than on price.

Note also that `local-ai`/Ollama sizing is **not covered by
[sizing.md](sizing.md)** — those measurements used a fake model provider and say
nothing about model memory.

### Trap 9 — Image supply chain

Cost: **$0**, and worth a line only because the question gets asked.

Tamtree's chart runs maintained upstream images directly, with an optional GHCR
mirror at effectively zero cost. A hardened-image subscription with a CVE SLA is
a real product and a real expense; whether compliance requires one is a policy
question, not a cost one. The chart deliberately does **not** depend on any
vendor's image filesystem layout — see
[kubernetes.md](../choose-a-setup/kubernetes.md) for why that decision was made and then reversed.

---

## Storage growth

From measurements across **54,075 real runs** ([sizing.md](sizing.md)):

```
monthly_growth_MB = (runs_per_month / 1000) × 13.7
```

| Component | Per 1,000 runs | Bounded? |
|---|---|---|
| Temporal database | 5.76 MB | **Yes** — by namespace retention |
| Object store | 5.98 MB | **No — nothing purges it** |
| App database | 1.96 MB | Partly — `run_events` retention only |
| **Total** | **13.7 MB** | |

### Temporal reaches a steady state; the object store does not

The chart creates its namespaces with **`--retention 72h`**, so Temporal's
database does not grow without bound — it plateaus at roughly three days of
runs:

| Retention | Steady state at 10k runs/mo | at 100k | at 1M |
|---|---|---|---|
| **72h (shipped default)** | **~5.8 MB** | ~58 MB | ~576 MB |
| 7 days | ~13 MB | ~134 MB | ~1.3 GB |
| 30 days | ~58 MB | ~576 MB | ~5.6 GB |

**The object store has no equivalent.** There is no retention purge workflow in
the product — I looked, and it does not exist. So run artefacts accumulate for
the life of the deployment:

| Runs/month | Object store after 1 year | App DB after 1 year |
|---|---|---|
| 10,000 | ~0.7 GB | ~0.2 GB |
| 100,000 | ~7.0 GB | ~2.3 GB |
| 1,000,000 | ~70 GB | ~23 GB |

At €0.0572/GB on Hetzner, 70 GB is €4.00/month — so this is a *housekeeping*
problem long before it is a cost one. Plan a lifecycle rule on the bucket, or
`bucket_versioning`'s 90-day noncurrent expiry will be the only thing in your
deployment that ever deletes anything.

!!! warning "These figures assume prompt capture is off"
    It is off by default. Turning it on adds an object of **up to 256 KB per
    model call**, which will dominate every number in this section — a
    100,000-run month with three model calls per run could add ~77 GB by
    itself. Re-derive rather than scaling these rows.

---

## Which shape am I?

```mermaid
flowchart TD
    A[Trying it out] --> B{More than one person<br/>depends on it?}
    B -- No --> Q[Quickstart on your laptop]
    B -- Yes --> C{Can you lose the database<br/>and shrug?}
    C -- Yes --> S[Single server]
    C -- No --> D{Do you have a<br/>platform team?}
    D -- No --> M[Single server +<br/>managed Postgres]
    D -- Yes --> E{More than one machine's<br/>worth of workers?}
    E -- No --> M
    E -- Yes --> K[Kubernetes]
```

**Quickstart — evaluation, on your laptop.** `docker compose up`, no TLS, no
backups, `file://` object store. Costs nothing.
→ [Quickstart](../../get-started/try-it.md)

**Single server — up to the team band, one operator.** Everything in one
Compose stack behind Caddy, backed up with restic. **≈€7–13/month on Hetzner
Arm.** This is the right answer far more often than its price suggests: it
carries 50 concurrent runs, and the measured idle floor is 1.33 GiB.
→ [Running on one server](../choose-a-setup/one-server.md) · [Bill 1](#bill-1-budget-hetzner-one-vm)

**Single server + managed Postgres — durability first.** Same shape, but the
database is someone else's problem to keep alive. **≈$79–109/month on
DigitalOcean.** Take this step the moment losing the database would be a bad day
rather than an inconvenience — it is the cheapest large reduction in risk
available here.
→ [Bill 2](#bill-2-mid-digitalocean-one-vm-managed-postgres)

**Kubernetes — org band, or a platform team you already have.**
**≈$285/month verified floor before storage and egress**, and the control plane
plus NAT cost more than the application's compute. Worth it when you need more
workers than one machine holds, or when a single host being a single point of
failure is unacceptable.
→ [Running on Kubernetes](../choose-a-setup/kubernetes.md) · [Bill 3](#bill-3-enterprise-aws-eks-medium-preset)

**Multi-VM Compose — rare, and say so.** Two or three Docker hosts with an
external Postgres and S3 works, and nothing here provisions it. If you have
outgrown one VM but do not want Kubernetes, this is a real option that you will
be operating by hand.

**Hosted SaaS — not available.** There is no hosted Tamtree to buy. The
reference architecture for one is a design document, not a product.

---

## Where these numbers come from

| Source | Verified | Check at |
|---|---|---|
| Hetzner Cloud | 2026-07-28 | [hetzner.com/cloud](https://www.hetzner.com/cloud/) |
| DigitalOcean Droplets | 2026-07-28 | [digitalocean.com/pricing/droplets](https://www.digitalocean.com/pricing/droplets) |
| DigitalOcean Managed DB | 2026-07-28 | [digitalocean.com/pricing/managed-databases](https://www.digitalocean.com/pricing/managed-databases) |
| Amazon EKS | 2026-07-28 | [aws.amazon.com/eks/pricing](https://aws.amazon.com/eks/pricing/) |
| Amazon VPC / NAT | 2026-07-28 | [aws.amazon.com/vpc/pricing](https://aws.amazon.com/vpc/pricing/) |
| EC2 / RDS / ElastiCache rates | 2026-07-28 | [instances.vantage.sh](https://instances.vantage.sh/) |
| Google Kubernetes Engine | 2026-07-28 | [cloud.google.com/kubernetes-engine/pricing](https://cloud.google.com/kubernetes-engine/pricing) |
| Temporal Cloud | 2026-07-28 | [temporal.io/pricing](https://temporal.io/pricing) |
| Tamtree's own growth and idle figures | 2026-07-27 | [sizing.md](sizing.md) |

Nothing on this page was priced against a running deployment — this repository
has no cloud account. These are list prices assembled into bills, which is a
forecast rather than an invoice.
