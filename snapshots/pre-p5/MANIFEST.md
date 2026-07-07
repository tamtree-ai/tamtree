# Pre-P5 checkpoint — 2026-07-07

Marking the dev environment before P5 (Connectors & MCP) work on branch `p5/connectors`.

## Git

| Item | Value |
|------|--------|
| Tag | `pre-p5` |
| Branch | `p5/connectors` (created from tagged commit) |
| Plan | `~/sites/agent-orchestrator/archive/composer-p5-plan.md` |

## Database

| Item | Value |
|------|--------|
| File | `tamtree.dump` (PostgreSQL custom format, `-Fc`) |
| DB | `tamtree` on `localhost:5432` |
| Migration head | `0010` (cost/budgets) |
| Source container | `tamtree-dev-postgres-1` |

### Restore app DB

```bash
# Postgres must be running (make infra)
docker exec -i tamtree-dev-postgres-1 pg_restore -U tamtree -d tamtree \
  --clean --if-exists --no-owner --role=tamtree < snapshots/pre-p5/tamtree.dump
```

Temporal DBs (`temporal`, `temporal_visibility`) were **not** snapshotted — in-flight workflow history is disposable for this checkpoint.

## Object store

| Item | Value |
|------|--------|
| File | `objects.tgz` |
| Source | `.tamtree/objects/` (file:// dev backend) |

### Restore object store

```bash
cd ~/sites/tamtree
rm -rf .tamtree/objects
mkdir -p .tamtree
tar -xzf snapshots/pre-p5/objects.tgz -C .tamtree
# if tarball root is objects/:
# tar -xzf snapshots/pre-p5/objects.tgz -C .tamtree
```

## Full rollback (code + data)

```bash
cd ~/sites/tamtree
git checkout pre-p5
# then restore DB + objects as above
make gates
```

## Not captured

- Redis (ephemeral pub/sub + replay buffer)
- Temporal workflow history (separate DBs)
- `.env` (local secrets — copy separately if needed)
