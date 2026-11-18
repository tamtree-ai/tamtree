# Hosting it for almost nothing

Put Tamtree online, reachable and backed up, for free or for about the price of a coffee a month, before anyone else depends on it.

!!! info "Before you start"
    For operators running Tamtree before it has users. You will follow [Running on one server](one-server.md) on the server you pick here. Takes about an hour, plus sign-up time.

## What it is

There are two answers: one that is truly $0 a month, and one that costs about a coffee and holds no surprises. Both use the [one-server setup](one-server.md); neither needs Kubernetes.

!!! warning "Prices and allowances checked on 2026-07-29"
    Free tiers change more than paid ones, and both providers below changed their terms in June 2026. Each figure links to its source. Check again before you rely on it.

## Which one

| | Oracle Always Free | Hetzner CAX11 |
|---|---|---|
| Cost | $0 | €7.13 a month |
| Memory | 12 GB (use less; see below) | 4 GB |
| Processor | Arm (Ampere A1) | Arm (Ampere) |
| Availability | often "out of capacity" | always available |
| Changes to terms | without notice, and recently | announced |
| Good for | truly free, if you accept the terms | not having to think about it |

Choose Hetzner if the €7 does not matter to you. Oracle is free and real, but free on Oracle's terms, which are set out below.

Both work because the published image is built for `linux/arm64` as well as amd64. Before July 2026, neither was an option.

```mermaid
flowchart TD
    Q{"Is €7 a month<br/>a problem?"} -- "no" --> H["Hetzner CAX11<br/>no surprises"]
    Q -- "yes" --> O{"Can you accept<br/>Oracle's terms?"}
    O -- "yes" --> F["Oracle Always Free<br/>size it at 1 OCPU / 6 GB"]
    O -- "no" --> H
```

## Option A: Oracle Cloud Always Free ($0)

Checked against [Oracle's Always Free resource list](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm):

| Resource | Allowance |
|---|---|
| Ampere A1 compute | 1,500 OCPU-hours and 9,000 GB-hours a month: 2 OCPU / 12 GB running all the time |
| Block volume | 200 GB in total (boot and block), 5 backups |
| Object storage | 20 GB, 50,000 API requests a month |
| Outbound transfer | 10 TB a month |

That is well over what Tamtree needs. Measured at rest, all four containers together use 1.33 GiB ([Sizing](../size-and-cost/sizing.md)), so even the team size fits with room to spare.

### Make the instance smaller, or Oracle takes it back

This catches people, and the fix is not what you would expect.

Oracle takes back an Always Free instance when, over 7 days, all three of these are true:

- CPU use (95th percentile) is under 20%;
- network use is under 20%;
- memory use is under 20% (A1 shapes only).

A Tamtree with no users yet meets all three. It is idle, and on the full 12 GB its 1.33 GiB at rest is only 11% of memory, under the line.

You only need to break one condition, and memory is the one you can control, by allocating less:

| Allocate | Memory use at rest | Result |
|---|---|---|
| 12 GB | 11% | can be taken back |
| 8 GB | 17% | can be taken back |
| 6 GB | 22% | above the line |
| 4 GB | 33% | comfortable, but little room to grow |

Allocate 1 OCPU and 6 GB. That is above the threshold even at rest, any real use pushes it higher, and you keep the rest of your allowance for a second instance if you ever want one.

Do not fix this with a scheduled job that burns CPU. Forums suggest it, and it works, but you pay in electricity and noise to keep a number up, when the right size does it for free.

### Three more things to know

Capacity: "Out of capacity" is common for A1 in popular regions. Try again, or choose a quieter home region. You cannot change the region after your account is created.

Terms change without notice: the A1 allowance was 4 OCPU / 24 GB until 15 June 2026, when Oracle halved it to 2 / 12 with no announcement, email or blog post. People found out when their instances stopped ([InfoQ](https://www.infoq.com/news/2026/07/oracle-cloud-free-tier-limits/)). Expect it could happen again.

No SLA: Oracle owes you nothing here. That is fine while nobody uses your instance, and not fine once someone depends on it.

### The firewall problem that wastes an afternoon

Oracle's Ubuntu images come with strict `iptables` rules of their own. Opening ports 80 and 443 in the VCN security list is not enough: traffic reaches the server and is dropped there. Caddy still gets a certificate, but the site does not answer, which looks like a Caddy problem and is not.

```sh
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80 -j ACCEPT
sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 443 -j ACCEPT
sudo netfilter-persistent save
```

## Option B: Hetzner CAX11 (€7.13 a month)

| Item | | Monthly |
|---|---|---|
| `CAX11` | 2 vCPU / 4 GB Arm, 40 GB disk | €5.99 |
| Volume | 20 GB at €0.0572/GB | €1.14 |
| Traffic | 20 TB included | €0.00 |
| Total | | €7.13 |

Checked on 2026-07-28. This is the hobby bill from [What it costs](../size-and-cost/costs.md), which also explains why Arm now costs about a third of the x86 price for the same machine.

No waiting for capacity, no policy for taking instances back, no usage level to stay above. If Oracle's terms sound like too much homework, choose this.

## Set it up

You do not need a cloud-specific stack. `deploy/tofu/modules/cloud-init-compose` writes a first-boot configuration and calls no cloud API, on purpose, so it works for a server you created by hand in a console. There is no Oracle stack in the repository, and you do not need one.

Either paste the generated cloud-config as the instance's user data, or create the server and follow [Running on one server](one-server.md). Both end in the same place.

### Turn things down for now

| Setting | Value | Why |
|---|---|---|
| Object store | `file://` | allowed on one machine; no MinIO, bucket or credentials |
| Postgres, Redis, Temporal | the bundled containers | managed services are what you are avoiding paying for |
| `TAMTREE_ALLOW_OPEN_SIGNUP` | `false` (the default) | after the first account, people join by invitation; leave it off unless you want anyone on the internet to make their own workspace |
| Monitoring profile | off at first | saves memory; turn it on when something puzzles you |
| Backups | on | the one thing not to skip (see below) |

### Back it up anyway

No users does not mean no data. Your workflows, credentials and run history are the work you would actually mind losing.

Two free places to keep backups:

| Target | Free tier | Note |
|---|---|---|
| Cloudflare R2 | 10 GB, 1 million Class A and 10 million Class B operations a month, free egress | checked 2026-07-29; restic works with it as S3 |
| Oracle Object Storage | 20 GB, 50,000 API requests a month | keeps everything in one account; watch the request limit |

[Backup and restore](../keep-it-running/backup-restore.md) has the setup. Restore once before you need to: a backup nobody has restored is only a guess.

## When to move on

Not when the number of runs grows: runs take 13.7 MB per 1,000, and disk is never what forces a move. Move on when:

- someone else depends on it, because neither option has an SLA, and Oracle can take the instance back;
- losing the server would be bad, not just annoying. That is the time for a managed Postgres; [What it costs](../size-and-cost/costs.md) prices that step;
- you get near 150 runs at once, the measured limit for one server. [Sizing](../size-and-cost/sizing.md) shows where it slows and what to watch.

Most projects never need to move on. One server handles fifty runs at once.

## Next

- [Running on one server](one-server.md) to install on the server you chose.
- [Backup and restore](../keep-it-running/backup-restore.md) to set up backups.
- [What it costs](../size-and-cost/costs.md) and [Sizing](../size-and-cost/sizing.md) for later.
