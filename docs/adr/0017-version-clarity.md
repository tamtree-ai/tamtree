# ADR 0017 — The screen names the definition; restore never publishes; one editor at a time; versions can be deleted with their runs

**Status** Accepted · **Decided** 2026-10-25 · **Accepted** 2026-10-25 (merged to `main` as `a46a4a5c`)

*Planned in the `2026-10-24-version-clarity` planning subproject. The code that implements the decision is pinned
to `a46a4a5c`: the Version column's `formatRunVersion` at `packages/frontend/src/lib/format.ts:29 @ a46a4a5c`; the restore
route at `packages/server/tamtree_server/studio.py:2261 @ a46a4a5c`; the edit lock in
`packages/server/tamtree_server/edit_lock.py:113 @ a46a4a5c` (`acquire_edit_lock`), `edit_lock.py:142 @ a46a4a5c`
(`take_over_edit_lock`) and `edit_lock.py:171 @ a46a4a5c` (`check_edit_lock`), its routes at `studio.py:2406 @ a46a4a5c`,
and in the editor `packages/frontend/src/editor/useEditLock.ts:53 @ a46a4a5c` and `EditLockBand.tsx:15 @ a46a4a5c`; the
stale-save check at `packages/server/tamtree_server/draft_history.py:303 @ a46a4a5c` (`check_draft_base`) and
`packages/frontend/src/editor/StaleDraftBand.tsx:19 @ a46a4a5c`; the trigger previews at `studio.py:2318 @ a46a4a5c`
(schedule) and `studio.py:2350 @ a46a4a5c` (poll sample); the read-only version view at
`packages/frontend/src/pages/FlowEditorPage.tsx:560 @ a46a4a5c`; and version delete at `studio.py:2131 @ a46a4a5c`,
`packages/server/tamtree_server/version_cleanup.py:54 @ a46a4a5c` (`plan_version_cleanup`) and
`packages/server/tamtree_server/run_cascade.py:42 @ a46a4a5c` (`delete_runs`, shared with the privacy erase).
Migrations: `1792300000_flow_version_note`, `1792400000_flow_edit_locks`, `1792500000_draft_revision_api_source`,
`1792600000_version_delete_grants`.*

---

## Context

A review of workflow versioning confirmed that published versions are immutable on every write path. Every
editor path writes only the draft. Even so, authors believed they were editing the live version. The chip over
an editable canvas read `v2`, the run button was a bare **Run** (it ran the draft), and run lists never said
which definition a row executed. Acting on a version meant either republishing it (rollback) or nothing:
there was no way to put an old version back into the draft, or to test one, without publishing it.

Separately, the draft is a single document that autosaves about 1.2 s after every edit. With nothing
coordinating writers, two editors (or an editor and a `tamtree push`) silently overwrote each other. ADR 0016
made every overwrite recoverable, but recoverable isn't the same as prevented.

## Decision

1. **The screen names the definition.** Every surface that shows or runs a workflow says which one it is.
   The editor chip reads `Draft · N changes · vX live` (N is changed steps + connections against the live
   version), the run control reads **Run draft**, both run lists carry a **Version** column (`vN` / `Draft`),
   and a test result says what it ran on (`on v1`, `on Draft`).
2. **Restore never publishes.** `POST /api/flows/{id}/versions/{v}/restore` copies any version into the draft,
   gate-failed ones included, as a `restore` revision, and publishes nothing. Republishing stays a separate,
   gated act (**Republish vN**, formerly "Roll back"). Test cases can run against a chosen published version
   (`flow_version` on an eval run) without it going live. Child flows still run their live version until
   child pinning (G9) lands.
3. **One editor at a time** (the n8n 2.x model). An editor tab holds a per-flow edit lock in Postgres
   (`flow_edit_locks`), keyed by user + per-tab session. It renews every 20 s while the author is active and
   goes stale after 45 s without a renewal. Everyone else is read-only, can see who is editing, and can take
   over once the lock is stale (an admin at any time, audited). A draft write from a tab that doesn't hold
   the lock gets **423**.
4. **A stale save is refused, not merged.** Writers without an editor tab (`tamtree push`, import, the `/v1`
   PUT) don't take the lock. Instead an editor save names the draft revision it started from, and gets
   **409 `stale_draft`** when someone else has written since. The author then chooses to review, load the
   latest, or overwrite. The `/v1` PUT now records a draft revision (`api`), so it is undoable like every
   other writer.
5. A publish may carry a **note** ("What changed?"). It is as immutable as the version it describes.
6. **A version can be looked at without touching the draft.** `?version=N` opens it on the canvas read-only,
   through the same path as viewing a run: no draft write and no edit lock. Schedule and polling triggers can
   be tried on the draft (the next fire times from Temporal; one sample fetch with no dedupe state), so a
   throwaway publish is no longer the only way to see a trigger work.
7. **Versions are kept or deleted, never hidden.** `POST /api/flows/{id}/versions/delete` deletes chosen
   versions together with every run they made (the privacy erase's cascade: trace, assets, stored payloads)
   and their finished eval and gate runs. Each version is judged on its own and refused, with the reason,
   while it is live, the newest version, the newest published version, gating, or has an eval run or run
   still going. Version numbers are never reused: publish numbers `max + 1`, and the newest version is
   always kept.

## Consequences

- The confusion that started this ("editing a published flow looked like editing v2") is answered by copy, not
  by new mechanics. The mechanics were already right.
- Recovering or testing an old version no longer costs a publish, a trigger re-registration and a gate run.
- Concurrent editing is serialised rather than merged. Real-time co-editing remains out of scope. A forgotten
  tab blocks a teammate for at most 2 min + 45 s.
- Every studio draft writer carries a session header, and the editor tracks a base revision. A client that
  sends neither is unchecked, which keeps old CLIs and the API working.
- The `/v1` additions are all additive (ADR 0001): `flow_version` on eval runs, `note` on publish,
  `base_revision_id` on PUT, plus new optional response fields.
- Known limit: a sessionless studio save by the *same* person coalesces into their own checkpoint, so it
  doesn't trip the stale check. Only editor saves coalesce; push, import and API saves always insert.
- Deleting a version is irreversible and takes run history with it. The confirm previews exactly what goes,
  and the delete is audited (`flow.versions_delete`). Version-number aggregates (quality rollups, guardrail
  drift alerts) are left as they are. There is no retention policy yet (G19 is in the backlog).
- The deployed API role (`tamtree_app`) gains `DELETE` on `flow_versions` (migration `1792600000`).
  Immutability is still enforced on UPDATE by the 0031 trigger.
