# ADR 0007 — A digest batches items across runs with one Temporal workflow per key

**Status** Accepted · **Decided** 2026-10-07 · **Accepted** 2026-10-09 (merged to `main` as `14d096b8`)

*Planned in the `2026-10-07-digest-and-workspace-store` planning subproject. Code citations are
pinned to `14d096b8`, the merge that shipped it. Behaviour is specified in architecture §6.15.*

---

## Context

Workflows sometimes need to collect items from many runs and act on them once. The first
case is one email per burst of client comments. Tamtree has no shared state between runs:
`$vars` lasts one run, Postgres is read-only, and a parked Wait can't be cancelled. A
workaround in each calling product (cursor tables, "is it my turn" endpoints) gets rebuilt
every time and is easy to get wrong.

## Decision

- An **Add to Digest** step writes the item to `digest_items`
  (`packages/server/tamtree_server/digests.py:112 @ 14d096b8`), then calls
  `signal_with_start` on a `DigestWorkflow`
  (`packages/engine/tamtree_engine/workflows.py:655 @ 14d096b8`) whose id is the
  `(workspace, digest name, key)` (`packages/engine/tamtree_engine/digest.py:93 @ 14d096b8`).
- The workflow restarts its timer on every signal, and releases at `min(last + quiet,
  first + max_wait)` (`packages/engine/tamtree_engine/digest.py:97 @ 14d096b8`) or when
  `count >= max_items`.
- A release claims the rows and creates the run in one transaction
  (`packages/server/tamtree_server/digests.py:326 @ 14d096b8`), then starts
  `PipelineWorkflow` on the consuming flow. This is the `PollFireWorkflow` pattern
  (`packages/engine/tamtree_engine/workflows.py:587 @ 14d096b8`).
- The two ends of a digest are joined by the **digest name**, not the trigger id, because
  republishing recreates trigger rows.

## Consequences

- No locks and no polling. Temporal processes one workflow id at a time, which makes adds to
  the same key safe without a lock.
- Items are kept in Postgres, not in workflow history. History stays small, the UI can list
  waiting items, and an hourly sweep (`DigestSweepWorkflow`,
  `packages/engine/tamtree_engine/workflows.py:2640 @ 14d096b8`) recovers rows stranded by a
  lost signal.
- Two flows per digest. Releasing from the middle of a graph was rejected: the planner has no
  run boundary in the middle of a graph.
- A general workspace data store is still worth building, but it is a separate feature.
  Digest doesn't depend on it.

## Alternatives considered

- A store with a read-then-write debounce built in each flow: two runs can race, so items
  get lost or sent twice.
- Keeping items in signal payloads: history grows, Continue-As-New gets more complicated, and
  the items can't be listed from the UI.
- A Schedule Trigger polling the calling product: costs a database wake-up on every check,
  even when nothing is happening (the t-asset Neon finding F6).
