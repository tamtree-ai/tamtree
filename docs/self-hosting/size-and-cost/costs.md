# What it costs

Estimate the monthly infrastructure bill for running Tamtree from three worked examples, and see which choices change it most.

!!! info "Before you start"
    For operators and whoever approves the spend. Know roughly which size you need (see [Sizing](sizing.md)) and how many runs you expect a month. About 15 minutes to read.

!!! warning "Prices checked on 2026-07-28, and they change"
    Every figure is a **list price, per month, in the currency the provider publishes**, with no conversions. Each table says where it came from and links to the page to check it against.

    Rows come in two kinds:

    - **Verified:** read from the provider's own pricing page on 2026-07-28.
    - **⚠️ Not verified:** the provider's page is drawn by JavaScript and could not be read. These rows have a link and no number, so that no guessed price looks real.

    Hetzner **raised its prices on 15 June 2026**, the CPX line by about 2.4 to 2.75 times. Any Tamtree sizing advice written before that date is out of date.

!!! warning "Model spend is usually the biggest bill"
    Nothing on this page includes model or API spend, and at any real volume it outweighs everything here. A team-size install costs €13 a month to run and can spend that in an hour of model calls.

    The two are tracked separately and never mixed in the tables below. For model spend, use Tamtree's [budgets](../../user-guide/runs/budgets.md) and usage records, which count it per workspace.

## The three bills at a glance

| | One server | One server + managed database | Kubernetes |
|---|---|---|---|
| Setup | one VM, Compose | one VM + managed Postgres | Kubernetes |
| Provider | Hetzner | DigitalOcean | AWS EKS |
| Size | hobby to team | team | team to organisation |
| **Verified cost, team size** | **€12.78/month** | **$108.90/month** | **$288.35/month** |
| Not yet priced | backup storage | Spaces | storage, load balancer, egress |

For the same workload, Kubernetes costs about **20 times** the single server. What it buys is managed failover, a Kubernetes control plane someone else patches, and the ability to add machines.

## Bill 1: Hetzner, one server

Prices checked 2026-07-28 against [Hetzner Cloud pricing](https://www.hetzner.com/cloud/) (after 15 June 2026), and cross-checked against [Northflank's breakdown](https://northflank.com/blog/hetzner-cloud-server-price-increases) and [CostGoat](https://costgoat.com/pricing/hetzner). **Without VAT**, for the Germany and Finland regions, with 20 TB of traffic included.

### Choose the Arm servers

This is the biggest saving on the page. Since July 2026 the published image is built for `linux/arm64` as well as `linux/amd64`, so Hetzner's Arm servers run it unchanged.

| Plan | vCPU / RAM | Monthly | Same size on x86 | You save |
|---|---|---|---|---|
| **CAX11** | 2 / 4 GB | **€5.99** | CPX22 €19.49 | 69% |
| **CAX21** | 4 / 8 GB | **€10.49** | CPX32 €35.49 | 70% |
| **CAX31** | 8 / 16 GB | **€20.99** | CPX42 €69.49 | 70% |
| CAX41 | 16 / 32 GB | €40.99 | CPX52 €100.49 | 59% |

The June increase raised CPX prices 2.4 to 2.75 times and CAX prices about 1.31 times, so for the three smaller sizes x86 now costs about **three times as much for the same vCPU and memory**. Tamtree is limited by memory, not by the speed of one core, so x86 gains you nothing here.

### The team-size bill

| Line | Choice | Monthly |
|---|---|---|
| Server | CAX21: 4 vCPU / 8 GB, Arm | €10.49 |
| Block storage volume | 40 GB at €0.0572/GB | €2.29 |
| Egress | 20 TB included | €0.00 |
| IPv4 | included | €0.00 |
| ⚠️ Backup target | Storage Box for restic: [price not verified](https://www.hetzner.com/storage/storage-box/) | not priced |
| **Verified subtotal** | | **€12.78** |

Snapshots cost a **verified €0.0143/GB a month**, so 40 GB of snapshots is €0.57. They do not replace restic: a snapshot of a running database is only a crash-consistent image of the disk. They are cheap extra protection alongside it. See [Backup and restore](../keep-it-running/backup-restore.md).

**Hobby size:** CAX11 + a 20 GB volume = €5.99 + €1.14 = **€7.13 a month**, plus wherever you keep backups. That is the whole bill for a working install with HTTPS.

### What changes this bill

| Change | Effect |
|---|---|
| Arm to x86 | **×3.4** on the server line, for the same vCPU and memory |
| Next size up (CAX21 to CAX31) | +€10.50 |
| Volume size | €0.0572/GB, very little until stored files grow (see [Storage growth](#storage-growth)) |
| Egress | Free up to 20 TB |
| ⚠️ GPU for local models | Hetzner Cloud [does not offer GPUs](https://www.hetzner.com/dedicated-rootserver/matrix-gpu/); you need a dedicated server, priced separately. See [GPUs for local models](#gpus-for-local-models). |

!!! note "The Hetzner stack still defaults to x86"
    `deploy/tofu/stacks/hetzner-single-vm` defaults to `server_type = "cpx31"`, chosen before the June 2026 price change and before the image ran on Arm. At today's prices that is the expensive choice. Set `server_type = "cax21"` for the same 4 vCPU / 8 GB.

    The default has been left alone on purpose: Hetzner's plan names have changed across three generations, and this project has no account to confirm what you can order in your region. Check, then set it.

## Bill 2: DigitalOcean, one server and a managed database

Prices checked 2026-07-28 against [Droplet pricing](https://www.digitalocean.com/pricing/droplets) and [Managed Database pricing](https://www.digitalocean.com/pricing/managed-databases). In USD.

| Line | Choice | Monthly |
|---|---|---|
| Droplet | 4 vCPU / 8 GB Basic, 160 GB SSD | $48.00 |
| Egress | 5,000 GiB included; incoming traffic always free | $0.00 |
| Managed PostgreSQL | 1 vCPU / 2 GB, one node | $30.45 |
| ⚠️ Spaces (file storage and restic target) | [price not verified](https://www.digitalocean.com/pricing/spaces-object-storage) | not priced |
| **Verified subtotal** | | **$78.45** |

With the database one step up, at 2 vCPU / 4 GB ($60.90), the verified subtotal is **$108.90**. Plan on that figure: 2 GB is tight once Temporal's two databases share the cluster.

### Managed database or the bundled container

`use_managed_pg` moves Tamtree's database **and Temporal's two databases** onto the managed cluster. They share one cluster because a second would double the bill.

| | Bundled container | Managed cluster |
|---|---|---|
| Extra cost | $0 (shares the droplet) | $30.45 to $60.90 |
| Failover | none | needs a standby node, at extra cost (⚠️ not verified) |
| Point-in-time recovery | your restic snapshots | the provider's |
| Who is woken at 3am | you | the provider |

At $30 to $60 a month next to a $48 droplet, this roughly doubles the bill. It is still usually worth it once the install is more than an experiment: a lost database is the failure that takes longest to fix.

### What changes this bill

| Change | Effect |
|---|---|
| `use_managed_pg` | +$30.45 to +$60.90 |
| Standby node | ⚠️ [not verified](https://www.digitalocean.com/pricing/managed-databases); chosen when the cluster is created |
| Droplet 4 GB instead of 8 GB | $24.00 instead of $48.00 |
| `use_spaces_backup` | ⚠️ not verified |
| Egress | 5,000 GiB included with the 8 GB droplet, plenty for this workload |

## Bill 3: AWS EKS, the `medium` preset

This prices **what `deploy/tofu/stacks/aws-eks` builds** with its defaults. Checked 2026-07-28 against [EKS pricing](https://aws.amazon.com/eks/pricing/), [VPC pricing](https://aws.amazon.com/vpc/pricing/) and [Vantage's instance tables](https://instances.vantage.sh/). USD, US East, 730 hours a month.

| Line | Rate | Monthly |
|---|---|---|
| EKS control plane fee | $0.10/cluster/hr | $73.00 |
| Nodes: 2 × `m7g.large` (Graviton, 2 vCPU / 8 GiB) | $0.082/hr each | $119.72 |
| RDS `db.t4g.medium`, one zone (2 vCPU / 4 GB) | $0.065/hr | $47.45 |
| ElastiCache `cache.t4g.micro` | $0.016/hr | $11.68 |
| NAT gateway × 1 (`ha_nat = false`) | $0.045/hr | $32.85 |
| Public IPv4 × 1 | $0.005/hr | $3.65 |
| ⚠️ RDS gp3 storage, 50 GB | [not verified](https://aws.amazon.com/rds/postgresql/pricing/) | not priced |
| ⚠️ Network Load Balancer | [not verified](https://aws.amazon.com/elasticloadbalancing/pricing/) | not priced |
| ⚠️ S3 storage and requests | [not verified](https://aws.amazon.com/s3/pricing/) | not priced |
| ⚠️ NAT data processing | $0.045/GB **verified**, volume unknown | not priced |
| **Verified subtotal** | | **$288.35** |

Expect the real invoice to be noticeably higher once storage, the load balancer and egress are added. Note that **the control plane fee and the NAT gateway together ($105.85) cost almost as much as the two nodes running Tamtree ($119.72).** That is the price of Kubernetes itself, paid before any work runs.

### What changes this bill

| Change | Default | Effect |
|---|---|---|
| `ha_nat` | off | **+$32.85 per extra NAT gateway** |
| `db_multi_az` | off | **about ×2 on $47.45** |
| Node count 2 to 3 | 2 | +$59.86 |
| Graviton to x86 | `m7g.large` | ⚠️ `m6i.large` rate not verified; historically about 20% more |
| `bucket_versioning` | off | storage for old versions until the 90-day rule removes them |
| **EKS extended support** | n/a | **$0.10 to $0.60/hr; see [The EKS version deadline](#the-eks-version-deadline)** |
| `temporal_mode` | `self_hosted` | Temporal's pods fit the existing nodes, and its databases share RDS |

### Google GKE

For GCP, only GKE's **fees** were verified, not the prices of machines or databases, so there is no full bill. What was verified, from [GKE pricing](https://cloud.google.com/kubernetes-engine/pricing), is the part that most often surprises people:

| | Verified |
|---|---|
| Cluster management fee | **$0.10/cluster/hr, flat**, whether zonal, multi-zonal, regional or Autopilot |
| Free tier | **$74.40 a month in credits per billing account** |
| Who gets the free tier | **zonal and Autopilot clusters only** |

So for `regional = true`:

1. The **fee** is the same for zonal and regional clusters.
2. The **free-tier credit is not**: it covers zonal and Autopilot clusters only. A regional cluster therefore pays the full fee of about $73 a month that a first zonal cluster does not.
3. Separately, and usually costing more: `node_count` is **per zone**, so a regional cluster with `node_count = 2` runs **six** nodes across three zones.

## Cost traps

Each trap gives a **formula**, because the answer depends on your numbers.

### Temporal Cloud or running Temporal yourself

Checked 2026-07-28 against [Temporal pricing](https://temporal.io/pricing). Temporal Cloud bills by *actions*: each step a workflow takes, such as starting, running an activity or setting a timer, counts as one or more.

!!! warning "Tamtree cannot use Temporal Cloud yet"
    Temporal Cloud requires mTLS or an API key on every connection, and Tamtree's Temporal client supports neither, so both Kubernetes stacks refuse `temporal_mode = "cloud"` when you run `plan`. The comparison below is for when that changes, and is the case for changing it. See [Infrastructure as code](../choose-a-setup/infrastructure-as-code.md#choose-how-temporal-runs).

```
cloud_monthly = 100                                    # Essentials base, 1M actions included
              + 50 × (billable_actions_M)              # $50/M for the first 5M beyond included
              + 0.042  × active_GB   × 730             # active storage, $/GB-hour
              + 0.00105 × retained_GB × 730            # retained storage, $/GB-hour

billable_actions_M = max(0, (actions_per_run × runs_per_month − 1_000_000) / 1_000_000)
```

Above 5M billable actions the rate steps down toward $25/M. Only the two ends of that range could be verified, so do not estimate the middle from this page.

**Worked examples**, assuming 10 actions per run. This was not measured for Tamtree; use your own figure.

| Runs/month | Actions | Cloud | Running it yourself, extra cost |
|---|---|---|---|
| 100,000 | 1.0M | **$100** (all included) | up to about $60 (one extra node) + your time |
| 350,000 | 3.5M | **$225** | up to about $60 + your time |
| 600,000 | 6.0M | **$350** | about $60 to $120 + your time |

On the EKS stack, running Temporal yourself adds little: at first its pods fit the nodes you already run, and its two databases share the RDS instance you already pay for. The table allows for one extra node as it grows. The choice is therefore mostly about whether an hour or two of your time a month is worth more than the difference. Below about 1M actions a month, Cloud is $100 and running it yourself is about $60 plus your attention; either is reasonable.

### Managed Postgres or a container

```
premium = managed_monthly − 0        # the container shares hardware you already have
```

$30.45 to $60.90 on DigitalOcean, $47.45 for RDS `db.t4g.medium`. The container costs nothing extra, so the decision is about who restores the database at 3am and how much data a restore loses.

On Kubernetes the choice is clearer: **the chart's bundled Postgres is a single copy on one volume.** One node failure is an outage, and one `helm uninstall` loses the data. From the team size up, use a managed database.

### The NAT gateway

```
monthly = 730 × 0.045 × nat_count  +  0.045 × GB_processed
```

| Setup | Fixed | + 100 GB | + 1 TB |
|---|---|---|---|
| `ha_nat = false` (default) | $32.85 | $37.35 | $77.85 |
| 2 zones | $65.70 | $70.20 | $110.70 |
| 3 zones | $98.55 | $103.05 | $143.55 |

**The per-GB charge can exceed the gateway fee.** Every image pull, every model API call and every outgoing webhook passes through it. Workers calling a model provider heavily can run up a NAT bill in the thousands.

That is why `aws-eks` adds an **S3 gateway endpoint**: traffic to S3, which includes every file a run writes, skips the NAT gateway, and the endpoint is free. It is both cheaper and faster, so there is no setting to turn it off.

### Traffic between zones

⚠️ Rate [not verified](https://aws.amazon.com/ec2/pricing/on-demand/). AWS charges per GB in **both** directions between availability zones, which is easy to miss when reading a one-way price.

```
monthly = GB_crossing_AZ × rate × 2
```

This is one reason the stack uses **two zones by default**. A third zone adds a third more traffic between zones for extra durability that most installs of this size do not need, and the chart's `topologySpread` spreads pods across every zone you give it.

### Managed Redis or a container

```
premium = 11.68 (cache.t4g.micro)  or  memorystore_1GB  −  0
```

Tamtree uses Redis for short-lived data, such as caches, locks and the live stream of run events, and never as the only copy of anything. Losing it costs a cold cache, not data, and it was measured idling at **9 MiB**.

So the answer is the opposite of Postgres: at the team size a Redis container is a fine choice, and $11.68 a month buys convenience, not protection against data loss. Both Kubernetes stacks use managed Redis because the extra cost there is small, not because a container would be wrong.

### Egress

Egress grows with how much Tamtree is used, not with the size of the install, and it is where the providers differ most.

| Provider | Included | Verified |
|---|---|---|
| Hetzner | **20 TB/month** | ✅ |
| DigitalOcean (8 GB droplet) | **5,000 GiB/month**, incoming free | ✅ |
| AWS | free tier, then per GB | ⚠️ [not verified](https://aws.amazon.com/ec2/pricing/on-demand/) |
| GCP | per GB, by destination | ⚠️ [not verified](https://cloud.google.com/vpc/network-pricing) |

Tamtree sends more outgoing traffic than a typical web app. **Live run updates keep a connection open for the whole run**, and every outgoing webhook leaves the network. If your workflows use many webhooks or live views, the AWS or GCP bill has a line the Hetzner bill does not.

### The EKS version deadline

Each Kubernetes version gets 14 months of standard support on EKS, then 12 months of extended support. Verified: **$0.10/cluster/hr** during standard support, **$0.60/cluster/hr** during extended support.

```
$73/month  →  $438/month     # for doing nothing
```

That is **6 times the price because of a date**, not because of use. It is the largest avoidable cost on this page: upgrade `kubernetes_version` once a year, and put the date in a calendar.

### GPUs for local models

⚠️ GPU prices not verified for any provider.

```
break_even_tokens = gpu_monthly / api_price_per_token
```

Compare the GPU's monthly cost with what the same tokens would cost from an API at your volume. The API almost always wins until use is high and steady, because a GPU is billed whether or not a run is using it, and an API only per token. Local models are chosen for privacy or response time far more often than for price.

[Sizing](sizing.md) does not cover `local-ai` or Ollama: its measurements used a fake model provider and say nothing about the memory a model needs.

### Hardened images

Cost: **$0**.

Tamtree's chart runs maintained upstream images directly, with an optional GHCR mirror at almost no cost. Hardened-image subscriptions, with a guaranteed time to fix vulnerabilities, cost extra; whether you need one is a compliance question. The chart does **not** depend on any vendor's image file layout; [Running on Kubernetes](../choose-a-setup/kubernetes.md#the-bundled-services-and-why-the-chart-writes-its-own) explains why.

## Storage growth

From measurements across **54,075 real runs** ([Sizing](sizing.md)):

```
monthly_growth_MB = (runs_per_month / 1000) × 13.7
```

| What | Per 1,000 runs | Does it stop growing? |
|---|---|---|
| Temporal database | 5.76 MB | **Yes**, through namespace retention |
| Object store | 5.98 MB | **No**, run data is kept until you delete it |
| App database | 1.96 MB | Partly: trace rows are removed after each workspace's retention period |
| **Total** | **13.7 MB** | |

### Temporal levels off; stored files do not

The chart and Compose create Temporal's namespaces with **`--retention 72h`**: Temporal deletes a finished workflow's history 72 hours after it ends. Its database therefore stops growing at about three days of runs:

| Retention | Steady size at 10k runs/month | at 100k | at 1M |
|---|---|---|---|
| **72h (the default)** | **about 5.8 MB** | about 58 MB | about 576 MB |
| 7 days | about 13 MB | about 134 MB | about 1.3 GB |
| 30 days | about 58 MB | about 576 MB | about 5.6 GB |

The object store has daily clean-ups for some files: orphaned files under `binary/` after 30 days (`TAMTREE_BINARY_GC_TTL_DAYS`), captured model payloads (from prompt capture) when their trace rows expire, and expired resume links (the URLs an outside system calls to continue a paused step). **Run data under `runs/` is not cleaned up.** It is deleted only when someone erases a run for privacy or deletes its workspace, so it builds up for the life of the install:

| Runs/month | Object store after 1 year | App database after 1 year |
|---|---|---|
| 10,000 | about 0.7 GB | about 0.2 GB |
| 100,000 | about 7.0 GB | about 2.3 GB |
| 1,000,000 | about 70 GB | about 23 GB |

At €0.0572/GB on Hetzner, 70 GB is €4.00 a month, so this is a housekeeping problem long before it is a cost. Plan a lifecycle rule for the bucket. With `bucket_versioning` on, its 90-day rule removes only old versions of files, never the current ones.

!!! warning "These figures assume prompt capture is off"
    It is off by default. Turning it on stores an object of **up to 256 KB for every model call**, which outweighs every number in this section: a 100,000-run month with three model calls per run could add about 77 GB on its own. Work the numbers out again; do not scale these rows.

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

**Quickstart: trying it out on your laptop.** `docker compose up`, with no HTTPS, no backups and a `file://` object store. Costs nothing. See [Quickstart](../../get-started/try-it.md).

**Single server: up to the team size, one operator.** Everything in one Compose stack behind Caddy, backed up with restic. **About €7 to €13 a month on Hetzner Arm.** This is the right choice far more often than its price suggests: it carries 50 runs at once, and needs only 1.33 GiB at idle. See [Running on one server](../choose-a-setup/one-server.md) and [Bill 1](#bill-1-hetzner-one-server).

**Single server with managed Postgres: when the data matters.** The same setup, with the database kept alive by the provider. **About $79 to $109 a month on DigitalOcean.** Make this move once losing the database would be a serious problem; it is the cheapest large cut in risk available. See [Bill 2](#bill-2-digitalocean-one-server-and-a-managed-database).

**Kubernetes: the organisation size, or a platform team you already have.** **About $288 a month verified, before storage and egress**, and the control plane fee plus NAT cost almost as much as the machines running Tamtree. Worth it when you need more workers than one machine holds, or cannot accept one machine as a single point of failure. See [Running on Kubernetes](../choose-a-setup/kubernetes.md) and [Bill 3](#bill-3-aws-eks-the-medium-preset).

**Compose across several servers: rare.** Two or three Docker hosts with an external Postgres and S3 works, but nothing here sets it up. If you have outgrown one server and do not want Kubernetes, it works, but you set it up and run it by hand.

**Hosted Tamtree: not available.** There is no hosted Tamtree to buy. The [reference architecture](../advanced/saas-reference.md) for one is a design only.

## Where these numbers come from

| Source | Checked | Check at |
|---|---|---|
| Hetzner Cloud | 2026-07-28 | [hetzner.com/cloud](https://www.hetzner.com/cloud/) |
| DigitalOcean Droplets | 2026-07-28 | [digitalocean.com/pricing/droplets](https://www.digitalocean.com/pricing/droplets) |
| DigitalOcean Managed DB | 2026-07-28 | [digitalocean.com/pricing/managed-databases](https://www.digitalocean.com/pricing/managed-databases) |
| Amazon EKS | 2026-07-28 | [aws.amazon.com/eks/pricing](https://aws.amazon.com/eks/pricing/) |
| Amazon VPC / NAT | 2026-07-28 | [aws.amazon.com/vpc/pricing](https://aws.amazon.com/vpc/pricing/) |
| EC2 / RDS / ElastiCache rates | 2026-07-28 | [instances.vantage.sh](https://instances.vantage.sh/) |
| Google Kubernetes Engine | 2026-07-28 | [cloud.google.com/kubernetes-engine/pricing](https://cloud.google.com/kubernetes-engine/pricing) |
| Temporal Cloud | 2026-07-28 | [temporal.io/pricing](https://temporal.io/pricing) |
| Tamtree's own growth and idle figures | 2026-07-27 | [Sizing](sizing.md) |

Nothing here was priced against a running install, because this project has no cloud account. These are list prices put together into bills, so treat them as a forecast.
