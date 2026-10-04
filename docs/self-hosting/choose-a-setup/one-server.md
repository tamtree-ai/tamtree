# Running Tamtree on one server

The shape most self-hosters want: one VPS, six containers, real TLS, restartable
without a human, operable by one person. It sits between the
[quickstart](../../get-started/try-it.md) — which is four containers on plain HTTP, meant
for your laptop — and Kubernetes, which you do not need yet.

Don't have the server yet? [Infrastructure as code](infrastructure-as-code.md) builds one and
runs everything below on first boot, and [What it costs](../size-and-cost/costs.md) prices it —
**≈€7–13/month** on current Hetzner Arm pricing.

Everything here uses the production overlay:

```sh
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

What that adds over the quickstart: Caddy terminating TLS with automatic
certificates, the app's ports taken off the host, restart policies, memory
limits from [measured numbers](../size-and-cost/sizing.md), log rotation, and secrets in files
rather than the environment.

## What to buy

From the [sizing bands](../size-and-cost/sizing.md): **4 GB for a hobby install, 8 GB for a
team**. RAM is what sizes this product — the app holds about 1.1 GB before it
serves a request. 2 vCPU and 4 GB is a real deployment; 1 GB is not.

Disk: 20–40 GB plus growth. Runs cost roughly **13.7 MB per thousand**, most of
it Temporal's database rather than Tamtree's own.

## Preparing the box

Ubuntu LTS assumed; adjust for your distribution.

```sh
# 1. A user that owns the deployment and can talk to Docker
sudo adduser --system --group tamtree
sudo usermod -aG docker tamtree

# 2. Firewall: SSH and the web, nothing else. The app's own ports are not
#    published on the host at all under the prod overlay — Caddy is the only
#    thing listening.
sudo ufw allow 22/tcp && sudo ufw allow 80/tcp && sudo ufw allow 443/tcp
sudo ufw enable

# 3. Unattended security updates
sudo apt install -y unattended-upgrades && sudo dpkg-reconfigure -plow unattended-upgrades

# 4. Swap, if the box has none. It will not save you from an undersized
#    machine, but it does turn some OOM kills into slowness.
sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile
sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

Point an A record at the box before the first boot. Caddy asks Let's Encrypt for
a certificate on startup, and that only works if DNS already resolves.

## Installing

```sh
sudo mkdir -p /opt/tamtree && sudo chown tamtree:tamtree /opt/tamtree
sudo -u tamtree git clone https://github.com/tamtree/tamtree /opt/tamtree
cd /opt/tamtree/deploy/docker

# Secrets first — as files, never in the environment (see below)
sudo -u tamtree ./secrets/init.sh
chmod 700 secrets && chmod 600 secrets/*.txt

# Configuration
sudo -u tamtree cp .env.example .env
sudo -u tamtree vi .env      # set DOMAIN and TAMTREE_PUBLIC_URL

# Pull the pinned images and start
sudo -u tamtree docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --wait
```

Then open `https://your-domain` and create the first account. **The first
account is the owner** — create it immediately, before anyone else finds the
box.

### Run it under systemd

So a reboot brings it back on its own:

```sh
sudo cp tamtree.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now tamtree
```

`ExecStart` uses `up -d --wait`, so a failed migration makes `systemctl start`
fail rather than return success over a half-started stack. After editing `.env`
or a compose file, `sudo systemctl reload tamtree`.

## Upgrading

The order matters, and two of these steps are recent enough that an operator
working from memory will skip them.

```sh
cd /opt/tamtree/deploy/docker

# Tell compose to use both files once, instead of passing -f twice per command.
# Put this line in .env and every `docker compose` below picks it up.
export COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml

# 1. Back up first. Always. See backup-restore.md.

# 2. Take the new version
git pull                       # or edit TAMTREE_IMAGE to a new pinned tag
docker compose pull

# 3. Migrate
docker compose run --rm migrate

# 4. Provision roles  <-- the step people miss
docker compose run --rm provision-roles

# 5. Restart
docker compose up -d --wait
```

**Why step 4 is not optional.** The application no longer connects as the
database owner. It runs as `tamtree_app` and `tamtree_engine`, which are
`NOBYPASSRLS` so row-level security actually enforces — and a production boot
*refuses to start* if a runtime URL resolves to a superuser. Skipping
`provision-roles` is not a degraded start, it is no start.

**Do not skip step 3 because "no schema changed".** Migration `0057` is
grants-only, and without it every side-effecting tool call fails its
deduplication lookup with `InsufficientPrivilegeError` — at runtime, under load,
not at boot.

### When the plugin set changed

Plugins are installed at build time, never at runtime, so a plugin change means
a new image:

```sh
make plugins-recycle PLUGIN_SHAPE=prod
```

That single target does the whole loop: renders `third-party-plugins.txt` from
the declared plugin set, rebuilds the image, recreates **only** the app
container (`--no-deps`, so Postgres, Redis and Temporal are untouched), and then
blocks on `plugin rollout --wait` until every component reports the new set.

`PLUGIN_SHAPE=prod` matters — without it the recycle recreates your container
from the base file's defaults, dropping the prod overlay's memory limits and
file-backed secrets.

That loop is your CD pipeline. Tamtree ships no reconciliation controller on
purpose, and divergence is reported, never enforced by refusing a boot.

!!! note "Expect a brief 502 on this shape"
    Measured on a real recycle: one second of `502` while the single app
    container restarts, with every other probe returning 200. Caddy stays up
    throughout — it is the app behind it that is briefly absent. That is
    inherent to running one replica, and no amount of `--no-deps` fixes it.
    If you need a genuinely zero-downtime recycle, you need more than one app
    replica: the `scale` overlay, or Kubernetes with a rolling update.

!!! warning "The convergence gate has a blind spot"
    `rollout --wait` can report converged while a stale **webhook** process is
    still running old plugin code — that component writes no boot report. The
    `api` and `worker` components do report correctly. Until it is fixed, treat
    a converged result as covering those two, and recycle the webhook
    deliberately.

### Rolling back

Roll back the **image tag**, not the database:

```sh
docker compose pull && docker compose up -d --wait   # TAMTREE_IMAGE = the old tag
```

Migrations are additive, so version N−1 of the application runs against the N
schema. There are no down-migrations, and you should not write one.

## Routine maintenance

### Check partition coverage

Several tables are partitioned by month, and **nothing creates future
partitions yet**. The tables ship with the current month and the next one. When
that runs out, trace rows are dropped silently — runs keep succeeding, history
stops being recorded.

Check quarterly, and at every upgrade:

```sh
docker compose exec postgres psql -U tamtree -d tamtree -c "
  SELECT parent.relname AS partitioned_table,
         max(child.relname) AS newest_partition
  FROM pg_inherits
  JOIN pg_class parent ON parent.oid = pg_inherits.inhparent
  JOIN pg_class child  ON child.oid  = pg_inherits.inhrelid
  WHERE parent.relkind = 'p' AND child.relkind = 'r'
  GROUP BY 1 ORDER BY 1;"
```

On a freshly migrated instance that returns the current month, for example:

```
 partitioned_table   | newest_partition
---------------------+---------------------
 guardrail_events    | guardrail_events_202608
 online_eval_samples | online_eval_samples_202608
 run_events          | run_events_202608
 run_steps           | run_steps_202608
 usage_ledger        | usage_ledger_202608
```

Five tables, and the newest partition is **next month** — that is the whole
runway you have.

If the newest partition is the current month, add the next one:

```sql
CREATE TABLE run_events_202609 PARTITION OF run_events
  FOR VALUES FROM ('2026-09-01') TO ('2026-10-01');
```

### Watch the disk

```sh
docker system df                    # images and volumes
docker compose exec postgres psql -U tamtree -d tamtree -c "\l+"
```

Log rotation is configured (10 MB × 5 per service), so container logs are
bounded. Databases and the object store are not.

## Where the secrets live

`deploy/docker/secrets/*.txt`, mounted into the containers that need them, never
in the environment. Confirm with:

```sh
docker inspect tamtree-tamtree-1 | grep ROOT_KEY
#   TAMTREE_ROOT_KEY=                          <- empty
#   TAMTREE_ROOT_KEY_FILE=/run/secrets/root_key
```

Back up that directory somewhere other than this machine. Losing `root_key.txt`
means every stored credential is unrecoverable. Details and rotation in
[`deploy/docker/secrets/README.md`](https://github.com/tamtree/tamtree/blob/main/deploy/docker/secrets/README.md).

## When to leave this shape

Move on when one of these is true, not before:

| Signal | Where to go |
|---|---|
| Sustained p95 above your budget with CPU headroom left | Split the services: the `scale` overlay on a bigger box |
| Queue backlog that never drains | More workers — `scale` overlay, then Kubernetes |
| You need more than one host | S3-compatible object storage (`--profile minio` or your provider's) is the prerequisite; `file://` is refused multi-node |
| You need zero-downtime deploys or autoscaling | Kubernetes, via the Helm chart |

A single server takes you further than people expect. The measured saturation
point for the all-in-one shape was around **150 concurrent users** on 10 vCPU,
and nothing failed past it — latency degraded smoothly.
