# Backup and restore

Back up a Tamtree server every night, restore it when you need to, and know what the backup leaves out.

!!! info "Before you start"
    For operators running Tamtree with Docker Compose. You need somewhere off the server to keep backups: an S3-compatible bucket, an SFTP server, or a disk mounted from another machine. About 20 minutes to set up; plan an hour for your first practice restore.

## How it works

One container, the backup sidecar, runs next to Tamtree. Every night it dumps the databases with `pg_dump`, then sends the dumps and any locally stored files to [restic](https://restic.net/), a backup tool that encrypts the data and stores each piece only once. The restic repository lives somewhere other than this server.

```mermaid
flowchart LR
    A[("tamtree database")] --> D["backup sidecar<br/>pg_dump, nightly"]
    T[("temporal database")] --> D
    F["files in a file:// store"] --> D
    D --> R[("restic repository<br/>off the server, encrypted")]
```

```sh
cd deploy/docker
export COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml

docker compose --profile backup up -d                          # nightly
docker compose --profile backup run --rm backup backup.sh      # now
```

The schedule is `0 3 * * *` (03:00 every day) unless you set `BACKUP_CRON`. restic keeps 7 daily, 4 weekly and 6 monthly snapshots; change that with `BACKUP_KEEP_DAILY`, `BACKUP_KEEP_WEEKLY` and `BACKUP_KEEP_MONTHLY`.

## Set it up

Get two things right before the first run. If either is wrong, you only find out when you need the backup.

1. **Put the repository off this server.** A backup on the same disk as the database helps after a mistake such as a dropped table, but is lost with the server. In `deploy/docker/.env`, set `RESTIC_REPOSITORY` to an S3-compatible bucket, an SFTP target, or a volume mounted from another machine, with the credentials it needs. Compose refuses to start the sidecar without it.

    ```sh
    RESTIC_REPOSITORY=s3:https://s3.us-east-1.amazonaws.com/my-tamtree-backups
    AWS_ACCESS_KEY_ID=…
    AWS_SECRET_ACCESS_KEY=…
    ```

2. **Keep a copy of `secrets/restic_password.txt` somewhere else.** It is the key that encrypts the repository, and without it every backup is unreadable. `./secrets/init.sh` generated it when you [installed Tamtree](../choose-a-setup/one-server.md#install). Keep the second copy anywhere except the server being backed up.

## What is backed up

| | Backed up | Notes |
|---|---|---|
| Tamtree's database | Yes | `pg_dump -Fc`, taken as the database owner |
| Temporal's `temporal` database | Yes | the state of runs in progress; without it a restore has your data but no running work |
| Temporal's `temporal_visibility` database | No | Temporal's index for listing and searching workflows; the sidecar dumps `temporal` only |
| Files in a `file://` object store | Yes | the volume, mounted read-only into the sidecar |
| Files in an `s3://` object store | No | use your provider's versioning or replication |
| Database logins and passwords | No | not in a dump; `provision-roles`, which creates the logins Tamtree runs as, recreates them |
| Redis | No, on purpose | see below |
| `secrets/*.txt` | No | copy these by hand to somewhere off the server |

Temporal's databases grow faster than Tamtree's own: 5.76 MB per 1,000 runs, against 1.96 MB (see [Sizing](../size-and-cost/sizing.md)). A backup that dumps only `tamtree` leaves out Temporal's record of every run, including the runs in progress.

!!! warning "A failed Temporal dump does not fail the backup"
    If the `temporal` dump fails, the sidecar logs `WARNING: Temporal dump failed` and carries on with the Tamtree dump alone. The backup still counts as a success. Check the sidecar's logs (`docker compose logs backup`) after the first runs and now and then afterwards.

    No alert tells you when backups stop. After each successful backup the sidecar writes the time to `/var/backups/tamtree/last_success` in the `backup-staging` volume; [Monitoring](monitoring.md#what-raises-an-alert) explains why that is not turned into an alert.

With a managed database, such as `use_managed_pg` on the [DigitalOcean stack](../choose-a-setup/cloud-providers.md#use_managed_pg-a-managed-database), Temporal's databases sit on the same managed cluster. The provider's point-in-time recovery covers them, and the sidecar keeps dumping `tamtree` and `temporal` as well.

??? note "Why Redis is left out"
    Redis never holds the only copy of anything. It carries the live stream of run events, which is short and has its durable copy in Postgres. Losing Redis costs the end of a live view that was open at the time. Restoring an old Redis would be worse than starting empty, because it would replay events whose state in Postgres has moved on. Do not add Redis to the backup.

??? note "Why the dump runs as the owner"
    The `threads` schema, where conversations are stored, belongs to the `tamtree_threads` login and is not visible to the app or engine logins. A dump taken as one of those logins succeeds and leaves out every conversation.

    So `backup.sh` refuses to run with a runtime login, and before it reports success it checks that the dump contains the `threads` schema and the `plugin_set_revisions` table. Neither gap would show until a restore, so the backup checks for them.

## How much you can lose, and how long a restore takes

The recovery point (RPO) is how much recent work a restore can lose. The recovery time (RTO) is how long it takes to be running again.

| Setup | How | RPO | RTO | Notes |
|---|---|---|---|---|
| One server | this sidecar, nightly | 24 hours | about 1 hour | restic encrypts; the repository must be off the server |
| One server with managed Postgres | provider point-in-time recovery for both databases, restic for files | 5 minutes or less for the databases; 24 hours for files in a `file://` store; for `s3://`, only what bucket versioning keeps | depends on the provider, usually minutes | keep the sidecar running |
| Kubernetes with managed services | RDS or Cloud SQL point-in-time recovery across zones, S3 versioning and lifecycle rules, Temporal on its own Postgres with the same recovery | minutes | minutes to hours | the [OpenTofu stacks](../choose-a-setup/infrastructure-as-code.md) set this up |

!!! warning "The restore times are estimates"
    The restore has been tested end to end, but on a small dataset. Your restore time depends mostly on the size of the dumps and how fast you can download from the repository. Measure it with a [restore drill](#practise-restoring) on your own data, and use that number instead.

### The databases are not dumped at the same instant

Nightly dumps of two databases and a folder of files do not form one consistent snapshot. Tamtree's database and Temporal's are dumped seconds apart, and the files later still.

After a restore, Temporal may therefore retry a step whose effects in Tamtree's database are older than it expects. Idempotency keys limit the damage: each is kept for 24 hours, and while it is valid, a retried tool call that changes something outside Tamtree is recognised and not repeated. Backing up at a quiet hour also makes the gap close to nothing.

On a single server the RPO is 24 hours; this is not point-in-time recovery. If you need less than "last night", a more frequent schedule will not get you there; you need continuous archiving. See [Continuous archiving with WAL-G](#continuous-archiving-with-wal-g).

## Restore

If the server is gone, set up a new one first, as in [Restore onto a different machine](#restore-onto-a-different-machine). The restore deletes the databases and recreates them, so stop the application first. Compose starts Postgres for the restore if it is not running.

```sh
cd deploy/docker
export COMPOSE_FILE=docker-compose.yml:docker-compose.prod.yml

docker compose stop tamtree caddy
docker compose --profile backup run --rm restore restore.sh --yes
docker compose run --rm provision-roles      # roles are NOT in the dump
docker compose up -d --wait
```

`restore.sh` restores the latest snapshot. To pick another, list them with `docker compose --profile backup run --rm backup restic snapshots` and pass `restore.sh --snapshot <id>`.

The script:

1. drops each target database and creates it again, empty;
2. restores Tamtree's database, then Temporal's if the snapshot has it;
3. copies back any `file://` files and gives them to the app's user;
4. runs the database migrations, so a backup from the previous release restores into the current one.

If the Temporal restore fails, the script logs a warning and carries on: your data is back but runs that were in progress are not. Read the restore's output for `WARNING` and `NOTE` lines before you start the app.

??? note "Why it restores into an empty database"
    `pg_restore --clean` into an existing database does not work here: Postgres refuses to drop a partition's inherited primary key, so every partitioned table reports errors and `pg_restore` exits with a failure. Ignoring those errors would also hide real ones. Restoring into an empty database avoids both problems.

### Check four things after a restore

1. **It serves a request.** Run `scripts/deploy_smoke.py --base-url <your URL>` against it.
2. **The logins exist.** `provision-roles` is required: database logins are not in the dump, and in production Tamtree refuses to start with a superuser login.
3. **The plugin set.** A restored instance asks for the [plugins](../index.md#installing-plugins) the source instance was running, because the plugin set is stored in the database. If this image does not include those plugins, `tamtree plugin rollout` reports a mismatch until you rebuild the image or declare a new plugin set. Old `plugin_set_boot_reports` rows from the source instance are harmless; they are overwritten when each component starts.
4. **The monthly partitions.** An older backup may end before the current month. Run the check in [Running on one server](../choose-a-setup/one-server.md#check-the-monthly-partitions) and confirm the current month and the next two exist.

### Restore onto a different machine

Before the restore steps above:

1. Prepare the server and install Tamtree as in [Running on one server](../choose-a-setup/one-server.md#prepare-the-server), but do not start it.
2. Copy `secrets/` from your off-server copy. The restic password is needed to read the backup at all. If you generate a new root key (`secrets/root_key.txt`) instead, credentials encrypted with the old one cannot be recovered.
3. Copy `.env` across, with `RESTIC_REPOSITORY` and its credentials, and set `TAMTREE_PUBLIC_URL` and `DOMAIN` for the new machine.

## Practise restoring

Every three months and after every major upgrade, restore into a scratch environment and run the smoke test against it.

CI runs a smaller version on every change (`restore-smoke`): it adds test data, backs up, deletes everything, restores, and checks the data came back.

## Continuous archiving with WAL-G

When losing up to 24 hours is too much, use continuous archiving of the Postgres write-ahead log. [WAL-G](https://github.com/wal-g/wal-g) is the usual tool for self-hosted Postgres. It stores a base backup plus a constant stream of log segments, so you can restore to any moment within the retention period.

Tamtree does not ship it. It needs a sidecar that keeps up with the write volume, an archive that grows all the time, `archive_mode` and `archive_command` set on the database server, and a restore with many more steps. For a single server, the nightly dump is easier to get right. If you need point-in-time recovery, a managed Postgres with the provider's recovery is usually the better choice, with no sidecar to run and the provider on call for it.
