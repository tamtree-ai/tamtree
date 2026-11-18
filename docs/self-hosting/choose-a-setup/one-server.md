# Running on one server

Run Tamtree for real on one server: six containers, real HTTPS, starting again on its own after a reboot, and simple enough for one person to look after.

!!! info "Before you start"
    For operators. You need a Linux server you can SSH into (Ubuntu LTS is assumed), a domain name, and Docker with Compose. Takes about an hour the first time.

## What it is

This is the setup most self-hosters want. It sits between [Try it on your computer](../../get-started/try-it.md), which is four containers on plain HTTP for your laptop, and Kubernetes, which you do not need yet.

No server yet? [Infrastructure as code](infrastructure-as-code.md) creates one and runs everything below when it first boots, and [What it costs](../size-and-cost/costs.md) prices it: about €7 to €13 a month at current Hetzner Arm prices.

Everything here uses the production overlay:

```sh
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

Compared with trying it on your computer, that adds: Caddy, which handles HTTPS with automatic certificates; the app's ports taken off the host; restart rules; memory limits based on [measurements](../size-and-cost/sizing.md); log rotation; and secrets kept in files instead of environment variables.

```mermaid
flowchart LR
    U["Users"] -- "HTTPS 443" --> C["Caddy<br/>certificates"]
    C --> T["tamtree<br/>app + workers"]
    T --> P[("Postgres")]
    T --> R[("Redis")]
    T --> TM["Temporal"]
    T --> V[("Local volume<br/>stored data")]
```

## What server to get

From the [sizing bands](../size-and-cost/sizing.md): 4 GB of memory for a hobby install, 8 GB for a team. Memory is what decides the size: the app uses about 1.1 GB before it serves anything. 2 vCPU with 4 GB is a real deployment; 1 GB is not.

Disk: 20 to 40 GB, plus growth. Runs take about 13.7 MB per thousand, most of it in Temporal's database, not Tamtree's.

## Prepare the server

Ubuntu LTS is assumed; adjust for your distribution.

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

Point an A record for your domain at the server before the first start. Caddy asks Let's Encrypt for a certificate when it starts, and that only works once the domain resolves.

## Install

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

Then open `https://your-domain` and create the first account. The first account becomes the owner, so create it straight away, before anyone else finds the server. After that, sign-up is by invitation: invite people from **Settings → Members**. To let anyone who can reach the server make their own workspace, set `TAMTREE_ALLOW_OPEN_SIGNUP=true`. The first workspace's owners are also the only people who can declare the instance's plugin set, unless you name others in `TAMTREE_INSTANCE_OPERATORS`.

### Start it with systemd

So that a reboot brings Tamtree back on its own:

```sh
sudo cp tamtree.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now tamtree
```

`ExecStart` uses `up -d --wait`, so a failed migration makes `systemctl start` fail, instead of reporting success over a half-started setup. After editing `.env` or a compose file, run `sudo systemctl reload tamtree`.

### Give webhooks their own address (recommended)

A webhook's reply is written by whoever built the flow. Tamtree already stops a reply from running script in the studio, but serving webhooks from a separate address, such as `hooks.example.com`, means a reply never shares the studio's address at all.

1. Point a DNS record for the new name at the server.
2. Copy `deploy/docker/caddy-sites/webhook-origin.caddy.example` to `webhook-origin.caddy` in the same folder.
3. In `deploy/docker/.env`, set `WEBHOOK_DOMAIN=hooks.example.com` and `TAMTREE_WEBHOOK_PUBLIC_URL=https://hooks.example.com`.
4. Restart: `docker compose -f deploy/docker/docker-compose.yml -f deploy/docker/docker-compose.prod.yml up -d`.

Senders that still use `https://your-domain/webhook/...` keep working. When they have all moved to the new address, delete the `handle /webhook/*` block from `deploy/docker/Caddyfile`.

## Upgrade

Follow these steps in order. Two of them are recent enough that an operator working from memory tends to skip them.

```sh
cd /opt/tamtree/deploy/docker

# Tell compose to use both files once, instead of passing -f twice per command.
# Put this line in .env and every `docker compose` below picks it up.
export COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml

# 1. Back up first. Always. See backup-restore.md.

# Since the security sweep, the prod overlay refuses to start without
# POSTGRES_PASSWORD. An install that never set one was created with `tamtree`:
# put POSTGRES_PASSWORD=tamtree in .env first, and rotate it afterwards.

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

Step 4 is required. The application no longer connects as the database owner: it uses the `tamtree_app` and `tamtree_engine` roles, which cannot bypass row-level security, so the per-workspace separation really applies. In production, Tamtree refuses to start if a connection would use a superuser. Skipping `provision-roles` does not give you a weaker start; Tamtree does not start at all.

Do not skip step 3 even when no schema changed. Migration `0057`, for example, only changes permissions, and without it every tool call that changes something fails its duplicate check with `InsufficientPrivilegeError`, while running and under load, not at start-up.

### When the plugin set changed

Plugins are installed when the image is built, never while Tamtree runs, so a plugin change needs a new image:

```sh
make plugins-recycle PLUGIN_SHAPE=prod
```

That one command does everything: it writes `third-party-plugins.txt` from the declared plugin set, rebuilds the image, recreates only the app container (`--no-deps`, so Postgres, Redis and Temporal are untouched), and waits on `plugin rollout --wait` until every component reports the new set.

Include `PLUGIN_SHAPE=prod`. Without it, the container is recreated from the base file's defaults, losing the production overlay's memory limits and file-based secrets.

That command is your deployment pipeline. Tamtree has no controller that applies changes for you, on purpose, and a component running the old set is reported, never refused a start. [Updating plugins without downtime](../index.md#updating-plugins-without-downtime) explains the design.

!!! note "Expect a one-second 502 in this setup"
    Measured on a real recycle: one second of `502` while the single app container restarts, with every other check returning 200. Caddy stays up throughout; it is the app behind it that is briefly missing. One copy of the app always means this, and `--no-deps` cannot change it. For a recycle with no downtime at all, run more than one copy of the app: the `scale` overlay, or Kubernetes with a rolling update.

!!! warning "The rollout check can miss the webhook receiver"
    `rollout --wait` can report every component updated while an old webhook process still runs the old plugin code, because that component writes no start-up report. The `api` and `worker` components report correctly. Until this is fixed, read an updated result as covering those two, and recycle the webhook receiver yourself.

### Roll back

Roll back the image tag, not the database:

```sh
docker compose pull && docker compose up -d --wait   # TAMTREE_IMAGE = the old tag
```

Migrations only add things, so version N−1 of the application runs on version N's schema. There are no down-migrations, and you should not write one.

## Routine maintenance

### Check the monthly partitions

Five tables are split into one partition per month. Tamtree creates the partitions itself: a daily system schedule, run by the workers, keeps the current month and the next two in place. If a month's partition is missing, Postgres rejects new rows for that month.

Check that the schedule is keeping up after an upgrade, after restoring an old backup, and after the workers have been stopped for a while:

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

On a healthy instance, the newest partition of each table is two months ahead. In August 2026 it shows:

```
 partitioned_table   | newest_partition
---------------------+---------------------
 guardrail_events    | guardrail_events_202610
 online_eval_samples | online_eval_samples_202610
 run_events          | run_events_202610
 run_steps           | run_steps_202610
 usage_ledger        | usage_ledger_202610
```

If a table is behind:

1. Check the workers are running. The schedule's next daily run adds every missing month.
2. Look in the `tamtree` logs for `partition-maintenance schedule bootstrap failed`. The API creates the schedule when it starts, and logs that line if it could not.
3. To add a month by hand straight away, connect as the table owner, as above, and create it:

   ```sql
   CREATE TABLE run_events_202611 PARTITION OF run_events
     FOR VALUES FROM ('2026-11-01') TO ('2026-12-01');
   ```

### Watch the disk

```sh
docker system df                    # images and volumes
docker compose exec postgres psql -U tamtree -d tamtree -c "\l+"
```

Log rotation is set up (10 MB × 5 per service), so container logs stay bounded. Databases and the stored data are not.

## Where the secrets are

In `deploy/docker/secrets/*.txt`, mounted into the containers that need them, never in environment variables. To check:

```sh
docker inspect tamtree-tamtree-1 | grep ROOT_KEY
#   TAMTREE_ROOT_KEY=                          <- empty
#   TAMTREE_ROOT_KEY_FILE=/run/secrets/root_key
```

Back up that folder somewhere other than this server. Losing `root_key.txt` means every stored credential is lost for good. [`deploy/docker/secrets/README.md`](https://github.com/tamtree/tamtree/blob/main/deploy/docker/secrets/README.md) has the details and how to rotate them.

## When to move on

Move to a bigger setup when one of these is true, not before:

| Sign | Where to go |
|---|---|
| p95 latency stays above your target while CPU has room to spare | Split the services: the `scale` overlay on a bigger server |
| A queue backlog that never clears | More workers: the `scale` overlay, then Kubernetes |
| You need more than one server | First [move stored data to S3-compatible storage](../keep-it-running/move-files-to-s3.md) (`--profile minio` or your provider's); `file://` is refused across several machines |
| You need deployments with no downtime, or autoscaling | Kubernetes, with the Helm chart |

One server takes you further than people expect. The all-in-one setup reached its limit at about 150 users at once on 10 vCPU, and nothing failed beyond that: it only got gradually slower.

## Next

- [Backup and restore](../keep-it-running/backup-restore.md) before you rely on it.
- [Monitoring](../keep-it-running/monitoring.md) to find out when something is wrong.
- [Infrastructure as code](infrastructure-as-code.md) to build the server itself from code.
