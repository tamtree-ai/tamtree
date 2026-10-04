# Hosting it for (almost) nothing

For the stage before anyone else is using it: you want it online, reachable,
backed up, and costing nothing worth thinking about.

This page has two answers — one that is genuinely **$0/month**, and one that
costs about a coffee and will not surprise you. Both run the
[single-server shape](one-server.md); neither needs Kubernetes.

!!! warning "Prices and allowances verified **2026-07-29**"
    Free tiers move more than paid ones, and both providers below changed terms
    in June 2026. Each figure links its source. Re-check before you rely on it.

## Which one

| | Oracle Always Free | Hetzner CAX11 |
|---|---|---|
| Cost | **$0** | **€7.13/mo** |
| RAM | 12 GB (allocate less — see below) | 4 GB |
| Arch | Arm (Ampere A1) | Arm (Ampere) |
| Capacity | Often "out of capacity" | Always available |
| Terms change | **Silently, and recently did** | Announced |
| Good for | Genuinely free, if you accept the terms | Not thinking about it |

**Take Hetzner if the €7 is not the point.** Oracle is free and real, but it is
free on Oracle's terms, and this page is honest about what those are.

Both work only because the published image is built for **`linux/arm64`** as
well as amd64. Before July 2026 neither of these was an option.

---

## Option A — Oracle Cloud Always Free ($0)

Verified against
[Oracle's Always Free resource list](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm):

| Resource | Allowance |
|---|---|
| Ampere A1 compute | 1,500 OCPU-hours + 9,000 GB-hours per month — **2 OCPU / 12 GB** run continuously |
| Block volume | **200 GB** total (boot + block), 5 backups |
| Object storage | **20 GB**, 50,000 API requests/month |
| Outbound transfer | **10 TB/month** |

That is comfortably more than this product needs. The measured idle floor is
**1.33 GiB** across all four containers ([sizing](../size-and-cost/sizing.md)), so even the
team band fits with room over.

### ⚠️ Size the instance *down*, or Oracle will take it back

This is the part that catches people, and the fix is counter-intuitive.

Oracle reclaims an Always Free instance when, **over a 7-day period, all three**
of these hold:

- CPU utilisation (95th percentile) < 20%
- Network utilisation < 20%
- Memory utilisation < 20% — *A1 shapes only*

A pre-community Tamtree fails all three at once. It is idle by definition, and
on a full 12 GB allocation its 1.33 GiB floor is only **11% memory** — under the
line.

You only need to break **one** condition, and memory is the one you control by
doing less:

| Allocate | Idle utilisation | Verdict |
|---|---|---|
| 12 GB | 11% | ⚠️ reclaimable |
| 8 GB | 17% | ⚠️ reclaimable |
| **6 GB** | **22%** | ✅ above the line |
| 4 GB | 33% | ✅ comfortable, but tight for growth |

**Allocate 1 OCPU / 6 GB.** It sits above the threshold on the idle floor alone,
any real usage pushes it higher, and you keep the rest of your allowance for a
second instance if you ever want one.

Do not solve this with a cron job that burns CPU. It works, it is what the
forums suggest, and it is a worse answer: you would be paying with electricity
and noise to keep a metric up, when right-sizing does it for free and leaves the
box quieter.

### The other three caveats

**Capacity.** "Out of capacity" on A1 is common in popular regions. Retry, or
choose a quieter home region — and note the region is fixed once your tenancy is
created.

**They changed the terms silently.** The A1 allowance was **4 OCPU / 24 GB until
15 June 2026**, when it was halved to 2/12 with no announcement, no email and no
blog post — people found out when instances stopped
([InfoQ](https://www.infoq.com/news/2026/07/oracle-cloud-free-tier-limits/)).
Assume it can happen again.

**No SLA.** Nothing here is owed to you. Fine for a product with no users; not
fine the day one of them depends on it.

### The gotcha that wastes an afternoon

Oracle's Ubuntu images ship **restrictive `iptables` rules of their own**.
Opening 80 and 443 in the VCN security list is *not enough* — the packets reach
the host and get dropped there. Caddy will obtain a certificate over ACME and
the site will still not answer, which looks like a Caddy problem and is not.

```sh
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80 -j ACCEPT
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 443 -j ACCEPT
sudo netfilter-persistent save
```

---

## Option B — Hetzner CAX11 (€7.13/month)

| Line | | Monthly |
|---|---|---|
| `CAX11` | 2 vCPU / 4 GB Arm, 40 GB disk | €5.99 |
| Volume | 20 GB @ €0.0572/GB | €1.14 |
| Traffic | 20 TB included | €0.00 |
| **Total** | | **€7.13** |

Verified 2026-07-28 — the hobby-band bill from [What it costs](../size-and-cost/costs.md), which
also explains why Arm is now roughly a third of the x86 price for the same
machine.

No capacity lottery, no reclamation policy, no metric to keep above a line. If
Oracle's terms read as too much homework, this is the answer.

---

## Setting it up

The repository already has the piece you need, and it is not a cloud stack.

`deploy/tofu/modules/cloud-init-compose` **renders a first-boot configuration and
touches no cloud API**. That was deliberate — it means the same module drives a
VM you created by hand in a console. There is no Oracle stack in this repo and
you do not need one.

Either paste the rendered cloud-config as the instance's user-data, or create
the VM and follow [Running on one server](one-server.md) directly. Both end
in the same place.

### Turn things down for this stage

| Setting | Value | Why |
|---|---|---|
| Object store | `file://` | Allowed on single-node. No MinIO, no bucket, no credentials. |
| Postgres / Redis / Temporal | bundled containers | Managed services are the thing you are avoiding paying for. |
| `TAMTREE_ALLOW_WORKSPACE_CREATE` | `false` | Set it *after* you register the first workspace, or the internet can make its own. |
| Monitoring profile | off at first | Saves memory. Turn it on when something puzzles you. |
| Backups | **on** | The one thing not to skip — see below. |

### Back it up anyway

"No users" is not "no data" — it is your flows, your credentials and your run
history, and it is the work you would actually mind losing.

Two free targets, both fine:

| Target | Free tier | Note |
|---|---|---|
| **Cloudflare R2** | 10 GB, 1M Class A + 10M Class B ops/month, **free egress** | Verified 2026-07-29. Restic works against it as S3. |
| **Oracle Object Storage** | 20 GB, 50,000 API requests/month | Keeps everything in one account; watch the request cap. |

[Backup and restore](../keep-it-running/backup-restore.md) has the sidecar configuration. Restore
once, before you need to — a backup nobody has restored is a hypothesis.

---

## When to leave this shape

Not when the run count grows — growth is 13.7 MB per 1,000 runs and disk is
never what forces the move. Leave when:

- **Someone else depends on it.** Neither option above has an SLA, and Oracle's
  has a reclamation policy.
- **Losing the box would be bad**, rather than annoying. That is the moment for
  managed Postgres — [What it costs](../size-and-cost/costs.md) prices the step.
- **You approach ~150 concurrent runs**, the measured saturation point for one
  host ([Sizing](../size-and-cost/sizing.md) has the knee and the signals).

The honest thing about this page is that most projects never need to leave it.
One server carries fifty concurrent runs.

## Related

[Running on one server](one-server.md) · [What it costs](../size-and-cost/costs.md) ·
[Sizing](../size-and-cost/sizing.md) · [Backup and restore](../keep-it-running/backup-restore.md) ·
[Infrastructure as code](infrastructure-as-code.md)
