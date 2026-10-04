# Backup and restore

A backup that has never been restored is not a backup. This page tells you how
to take one, how to put it back, and what it does not cover.

The mechanism is one sidecar container: `pg_dump` for both databases, then
[restic](https://restic.net/) to an encrypted, deduplicated repository that
lives somewhere other than this machine.

!!! warning ""Both databases" means Temporal's too — check yours does"
    Temporal keeps its own `temporal` and `temporal_visibility` databases, and
    they grow **faster than the application's own** (5.76 MB per 1 000 runs
    against 1.96 — [Sizing](../size-and-cost/sizing.md)). A backup that dumps only `tamtree` is
    not backing up your run history.

    This matters most on the managed-database paths, where Temporal's databases
    sit on the same managed instance and are covered by the provider's PITR
    rather than by this sidecar — see [Infrastructure as code](../choose-a-setup/infrastructure-as-code.md).

```sh
cd deploy/docker
export COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml

docker compose --profile backup up -d                          # nightly
docker compose --profile backup run --rm backup backup.sh      # now
```

## Setting it up

Two things must be true before the first run, and both are easy to get wrong in
a way that only shows up when you need the backup.

**The repository must not be on this machine.** A backup on the same disk as the
database protects you from `DROP TABLE` and from nothing else. Set
`RESTIC_REPOSITORY` to an S3-compatible bucket, an SFTP target, or a mounted
volume from another host:

```sh
RESTIC_REPOSITORY=s3:https://s3.us-east-1.amazonaws.com/my-tamtree-backups
AWS_ACCESS_KEY_ID=…
AWS_SECRET_ACCESS_KEY=…
```

**Keep a copy of `secrets/restic_password.txt` somewhere else.** It encrypts the
repository. Without it the backups are unreadable — which is the one failure a
backup system must not have. `./secrets/init.sh` generates it; where you put the
second copy is your call, but "on the machine being backed up" is not an answer.

## What is backed up

| | Covered | Notes |
|---|---|---|
| App database | **Yes** | `pg_dump -Fc`, taken as the **owner** role |
| Temporal database | **Yes** | in-flight workflow state; without it a restore has data but no running work |
| Object store (`file://`) | **Yes** | the volume, mounted read-only into the sidecar |
| Object store (`s3://`) | **No** | use your provider's versioning/replication — see below |
| Cluster roles and passwords | **No** | not in a dump; recreated by `provision-roles` |
| Redis | **No, deliberately** | see below |
| `secrets/*.txt` | **No** | back these up separately, by hand, somewhere else |

### Why Redis is not backed up

Redis is never the system of record here. It carries the live event stream —
bounded, transport-only, with the durable copy in Postgres. Losing Redis costs
you the tail of an in-progress live view, and nothing else. Restoring a stale
Redis would be worse than starting empty, because it would replay events whose
durable state has moved on.

Do not "fix" this by adding Redis to the backup.

### The dump is taken as the owner, and that matters

Migration 0048 creates the `threads` schema owned by `tamtree_threads`, with no
grant to the app or engine roles. A dump taken as a runtime role **succeeds and
silently omits every conversation**.

`backup.sh` refuses to run as a runtime role, and then greps the dump's table of
contents for the `threads` schema and for `plugin_set_revisions` before
declaring success. Both are invisible until a restore, which is exactly why they
are checked at backup time.

## RPO and RTO

| Tier | Mechanism | RPO | RTO | Notes |
|---|---|---|---|---|
| **Budget** (single VM) | this sidecar, nightly | **24 h** | ~1 h | restic encrypted, off-box target required |
| **Mid** (managed Postgres) | provider PITR for both databases + restic for objects | **≤5 min** (DB), 24 h (objects unless the bucket is versioned) | provider-dependent, typically minutes | keep the sidecar running for objects only |
| **Enterprise** (k8s + managed everything) | RDS/CloudSQL PITR + multi-AZ, S3 versioning + lifecycle, Temporal on its own PG with the same PITR | minutes | minutes–hours | reference configuration in the Terraform stacks |

!!! warning "The RTO column is an estimate, not a measurement"
    The restore path has been exercised end to end, but on a small dataset. How
    long *your* restore takes is dominated by dump size and network throughput
    to the repository, neither of which generalises. Measure it on your own data
    — that is what the restore drill below is for — and replace this number with
    what you observe.

### The consistency window, stated honestly

Nightly logical dumps of two databases plus a directory of files are **not** an
atomic snapshot. The app database and the Temporal database are dumped seconds
apart, and objects later still.

A restore can therefore land in a state where Temporal wants to replay an
activity whose app-database effects are older than the workflow expects. What
protects you:

- **Idempotency keys** (24 h TTL) mean a replayed side-effecting tool call
  deduplicates rather than repeating.
- **Restoring to a quiet hour** shrinks the window to near-nothing.
- **The honest RPO is 24 hours** on the budget tier. This is not PITR and does
  not pretend to be.

If you need a tighter window than "last night", you need continuous archiving,
not a bigger cron schedule — see WAL-G below.

## Restoring

Stop the application first. The restore rewrites the databases underneath it.

```sh
cd deploy/docker
export COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml

docker compose stop tamtree caddy
docker compose --profile backup run --rm restore restore.sh --yes
docker compose run --rm provision-roles      # roles are NOT in the dump
docker compose up -d --wait
```

`restore.sh --snapshot <id>` restores a specific snapshot;
`docker compose --profile backup run --rm backup restic snapshots` lists them.

The script recreates each target database empty and restores into it. It does
not use `pg_restore --clean`, because Postgres refuses to drop a partition's
inherited primary key — every partitioned table would emit errors that
`pg_restore` counts and exits non-zero on, and tolerating those means tolerating
real errors too.

### After a restore, check four things

1. **Serve a request.** Run `scripts/deploy_smoke.py` against it. A restore that
   has not served a request has not been tested.
2. **Roles exist.** `provision-roles` is not optional — cluster roles live
   outside the dump, and a production boot refuses a superuser runtime URL.
3. **The plugin set.** A restored instance claims the *source* instance's
   desired plugin set, because `plugin_set_revisions` is instance-scoped state
   that travels with the dump. If this image does not carry those plugins,
   `tamtree plugin rollout` reports divergent until you rebuild or re-declare.
   Stale `plugin_set_boot_reports` rows from the source's components are
   harmless noise — they are overwritten at boot.
4. **Partition coverage.** A restore re-runs the same two-month partition
   bootstrap, so a dump whose rows fall outside the target's partitions will not
   load until you create the matching ones. See
   [Running on one server](../choose-a-setup/one-server.md#check-the-monthly-partitions).

### Restoring onto a different machine

Everything above, plus: copy `secrets/` across (or generate new secrets and
accept that credentials encrypted under the old `root_key` are unrecoverable),
and remember that `TAMTREE_PUBLIC_URL` and `DOMAIN` describe the *new* host.

## Restore drills

Quarterly, and after every major upgrade. A drill is not "check the snapshot
exists" — it is a restore into a scratch environment, followed by a smoke run.

CI runs a reduced version of this on every change: seed, back up, destroy,
restore, and assert the seeded data came back (`restore-smoke`). That gate
exists because the failure mode of a backup system is silence.

## WAL-G: the upgrade path, documented not shipped

When a 24-hour RPO is too wide, the answer is continuous WAL archiving —
[WAL-G](https://github.com/wal-g/wal-g) is the usual choice for self-hosted
Postgres. It ships base backups plus a continuous stream of WAL segments, giving
point-in-time recovery to any moment within the retention window.

What it costs: a sidecar that must keep up with write volume, an archive that
grows continuously rather than nightly, `archive_mode` and `archive_command` on
the server, and a restore procedure with materially more moving parts. It is not
a drop-in replacement for the nightly dump; it is a different operational
posture.

Tamtree does not ship it because the budget tier this shape targets is better
served by a simple thing that works than by a sophisticated thing that is
misconfigured. If you need PITR, you are probably at the point where managed
Postgres with provider PITR is the better trade — no sidecar, and someone else
carries the pager.
