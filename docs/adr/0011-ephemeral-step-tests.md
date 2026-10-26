# ADR 0011 — Test step is ephemeral; Continue from here is a run

**Status** Accepted · **Decided** 2026-10-21 · **Accepted** 2026-10-23 (merged to `main` as `702149e4`) · **Partly superseded by** [ADR 0013](0013-whole-flow-test-cases.md): a test case is no longer saved from an attempt; [ADR 0018](0018-send-plan.md): the step panel's Dry run / Send for real menu is replaced by the shared send setting

*Planned in the `2026-10-21-step-workbench` planning subproject. Citations in Context describe the code
this changed and are pinned to `b464b1c6`. The code that implements the decision is pinned to the merge,
`702149e4`: the endpoint at `packages/server/tamtree_server/studio.py:2259 @ 702149e4`, its staging in
`packages/server/tamtree_server/step_test.py:133 @ 702149e4`, and the attempts store in
`packages/frontend/src/editor/steppanel/attempts.ts:10 @ 702149e4`.*

---

## Context

The bench is built for fast iteration: a builder may test one step twenty times in a few minutes. The
plan stored every test as an ordinary run with replay lineage (`runs.replay_scope = 'step'`), which would
flood the runs panel, and proposed hiding those rows by default. The Code step already has a test path
that records no run: `POST /api/flows/{id}/nodes/{node}/test-code`
(`packages/server/tamtree_server/studio.py:2492 @ b464b1c6`), backed by side-effect-free plumbing in
`packages/server/tamtree_server/code_run.py @ b464b1c6`.

## Options

1. **Every test is a run**, hidden from the runs panel by default.
2. **Test step is ephemeral; Continue from here is a run.**
3. **Nothing from the bench is a run**, including Continue from here.

## Decision

**Option 2.**

- **Test step** executes through an ephemeral path: no `runs` row, nothing in the runs panel. It generalises
  `test-code` to every node type, and it must call the engine's own node execution, so a step behaves the
  same in a test as in a run. Its response carries the output, logs, the **Sent** record and the cost.
- **Attempts** live with the bench, in the editor's memory, newest 20 per step. They survive switching steps
  and collapsing the drawer, not a page reload. The way to keep one is **Save as test case**.
- **Continue from here** is a real run (`scope=from`), listed in the runs panel with its lineage
  (`replay_of_run_id`, `replay_scope`, `replay_step`).
- **Run all tests** stays an eval run, as planned.

## Consequences

- **The fast path is the default, not a fallback.** The open question of building a fast path only if p50
  exceeds 2 s is settled by this: Test step never goes through a workflow run. The engine's `scope=step` is
  still built, for case runs inside **Run all** and for steps the ephemeral path can't run (below).
- **What the ephemeral path can't run.** A step that suspends for an outside event
  ([ADR 0005](0005-step-suspension.md): approvals, waits, webhooks back) can't finish inside a request. Test
  step on one of these runs it as a real `scope=step` run instead, and says so in the run plan.
- **Upstream steps without data** run on the same ephemeral path first, under the same side-effect guard and
  dry-run default, and are named in the run plan.
- **Accountability without a run row.** LLM and tool costs are still written to the usage ledger, and a
  **Send for real** from Test step writes an audit event naming the step, the target and the user.
- **Moving to the next step** passes the attempt's output inline as the next step's input
  (`inputs: {port: items}` on the test body), since there is no run to point `source_run_id` at.
- **Saving a test case from an attempt** needs a body that isn't a run: `POST …/cases/from-attempt`, taking
  the attempt's scope, input, output and Sent record (the subproject's data model, §5).
- The Sent record is stored on the run step for real runs and returned, not stored, for ephemeral tests.
- Hiding attempt runs from the runs panel is no longer needed.
