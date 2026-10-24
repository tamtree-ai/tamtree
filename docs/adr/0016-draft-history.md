# ADR 0016 — The draft keeps its history; an autosave is never the only copy

**Status** Accepted · **Decided** 2026-10-23 · **Accepted** 2026-10-24 (merged to `main` as `e6476b3c`)

*Planned in the `2026-10-23-draft-history` planning subproject. The code that implements the decision is pinned
to `e6476b3c`: the recorder in `packages/server/tamtree_server/draft_history.py:143 @ e6476b3c` (`record_draft_revision`),
the removal rule at `draft_history.py:90 @ e6476b3c` (`removes_anything`) and retention at `draft_history.py:270 @ e6476b3c`
(`prune_draft_revisions`), migration `packages/server/tamtree_server/migrations/versions/1792200000_flow_draft_revisions.py`,
the shared write in `packages/server/tamtree_server/studio.py:1235 @ e6476b3c` (`_write_draft`) and the restores at
`studio.py:2133 @ e6476b3c` and `studio.py:2146 @ e6476b3c`, and in the editor
`packages/frontend/src/editor/DraftHistory.tsx:104 @ e6476b3c`, `StepSettingsHistory.tsx:131 @ e6476b3c` and
`draft-summary.ts:113 @ e6476b3c` (`removalNotice`, the undo toast).*

---

## Context

The editor autosaves about 1.2 s after every edit. That's what people asked for, and it has a cost: an
accidental clear (a step's settings wiped, a field list emptied) is saved before anyone notices.
`flows.draft_definition` is a single column that every write overwrites. ⌘Z covers the accident only while the
tab stays open. After a reload, a closed tab or a switch of device, the earlier draft was gone for good.

The other safety nets don't cover it. Published versions (`flow_versions`) keep only what was published, and
most editing never is. Run snapshots keep the draft only when a test run happens, and nothing restores from them.

Six code paths write the draft: editor save, roll back to a published version, apply a change proposal,
`tamtree push`, template import over an existing flow, and the dev seed.

## Decision

1. **Every write to the draft also records a revision** (`flow_draft_revisions`), on the same transaction and
   before the overwrite, so the two commit or roll back together. All user-reachable writers record, each
   labelled with its source. Only the dev seed does not.
2. **Editor saves are coalesced into checkpoints.** The newest revision is updated in place while the same person
   keeps editing (within 5 minutes) **and the save removes nothing**. Anything else inserts a new revision. A
   removal is a step, a connection or a param key that is gone, a list that got shorter, or a non-empty value
   emptied. It's checked on the server so every client gets the same rule. This is what makes the accident
   recoverable: the state just before a removal is always its own revision. Other sources always insert. A
   flow's first recorded write keeps the draft it replaces as a `baseline` revision (no bulk backfill).
3. **Retention is bounded:** every revision for 30 days, then the last revision of each day up to 90 days, then
   deleted. The newest revision of a flow is never pruned. Pruning runs on insert, per flow. (A year was
   rejected as too long. Comparable products keep 30–90 days: Make keeps scenario versions 60 days, and Notion
   page history is 7–90 days by plan. Published versions stay permanent anyway.)
4. **Everyone who can see the flow sees all its revisions, with author names.** Restoring needs edit rights.
5. **Restoring is itself an edit.** A whole-draft restore or a one-step restore writes through the same save path
   (validation, the code-managed override), records its own `restore` revision pointing at the one restored
   from, and reaches the canvas as one undo entry. Nothing in history is ever overwritten by a restore.
6. **Two ways back, both a few clicks away:** Draft history (a tab beside Published in Version history, opened
   from the "Saved · 2m ago" receipt), and Settings history for a single step. A removal also shows an Undo
   toast for the next few seconds, backed by the in-memory ⌘Z stack.

## Consequences

- A new tenant table under the RLS template. Both draft-writing roles (engine, and app for git sync and template
  import) hold insert, prune and checkpoint-column update grants.
- Draft writes take a row lock on the flow while deciding the checkpoint, so concurrent saves of one flow are
  serialised. Saves of different flows are unaffected.
- Storage grows with editing, but within bounds: one row per stretch of editing plus one per removal, at most 30
  days of full detail, and one row per day for 60 days after that.
- `flow_versions` stays what it was: immutable published versions with gates. Draft history doesn't replace it,
  and a publish shows in Draft history only as a marker read from it.

## Rejected

- **Persisting the ⌘Z stack in browser storage.** One device and one browser, lost when storage is cleared,
  invisible to teammates.
- **Turning autosave off.** It removes the convenience that was asked for.
- **Keeping draft history in `flow_versions`.** Those are immutable published versions with promotion gates, a
  different thing with different rules.
- **A row per save.** Several rows a minute while typing, so restore points would be hard to find and storage
  unbounded. Coalescing plus the removal split keeps the restore points that matter.
