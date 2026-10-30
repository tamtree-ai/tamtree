# ADR 0021 — Continue and Start at never run a step before their start

**Status** Accepted · **Decided** 2026-10-30 · **Accepted** 2026-10-30 (merged to `main` as `b1afd9b3`) · **Amends** [ADR 0020](0020-resume-plan.md) (the defaults for steps before the start point, `docs/adr/0020-resume-plan.md:59-60 @ b209f218`)

*Planned in the `2026-10-30-continue-gating` planning subproject. Citations of the new code are pinned to `b1afd9b3`.*

---

## Context

ADR 0020 made the plan always visible (D5) and fixed the defaults before the start point: a recorded step is reused,
and a step with **nothing recorded runs**. A sending step with nothing recorded gets no default. So **Continue from
here** and **Start at X** can execute steps before X. The plan lists those steps, but in use the author did not
expect it: the button's name says the earlier steps are done (Prasad, 2026-10-30).

The `/v1` replay already refused this case (`packages/server/tamtree_server/v1.py:2035 @ b1afd9b3`); the studio run panel did not.

## Decision

1. Continue from X is **allowed** for a Data from source when the plan for X has no step outside X's downstream
   that executes (a trigger and a step the author named to re-run aside), and, if X is wired, some wired source
   emits on the port X reads. The planner's own plan answers the first part; there is no second checker. An output
   counts if it is in the test case, pinned, or recorded in the source run, in that order. A `$node()` read of an
   empty port does not block, since the source run saw the same.
2. `/run-plan` returns the answer: `blocked` for the chosen start, and the blocked steps for Start at, each with a
   reason code: **no saved output** (not run, or expired) · **sent nothing** (empty, or the other branch) ·
   **no data**. No new endpoint.
3. **The panel blocks, not the step toolbar.** A blocked start disables the panel's Run and offers **Start at
   `<step>` instead**. Continue from here stays enabled. Start at lists every step and greys out the blocked ones.
   Changing Data from never moves the picked start.
4. With a start point, every step before it is **Reuse**, **Case** or **Pinned** (read-only). The "nothing recorded
   → Run" default and the "sending step with nothing recorded has no default" rule no longer apply before the
   start. The panel folds those rows into one summary line.
5. A recorded input that changed since the run does not block. It keeps the staleness warning.
6. **Resume** is Continue from the failed step on that run, with the same check and no exception.
7. **Test step is not gated.** It keeps running the earlier steps it needs and says which ones.
8. **The server does not refuse requests yet.** Refusing a `scope=from` start that fails the check is a later
   decision with its own `/v1` contract change.

## Consequences

- Continue and Start at never execute anything before their step. To run missing steps, the author starts
  earlier, so the first step that executes is one they chose.
- Whether a step is available depends on the picked run, so switching Data from changes which steps can be
  picked. The reason text names the run.
- `/run-plan` gains two additive fields; `CONTRACTS_VERSION` is unchanged, the `/v1` snapshot and clients are
  regenerated.
- Both reasons come from the per-port item counts of the outputs `recorded_steps` already loads for each plan, so
  the check adds no IO. ADR 0020's "an expired output is listed as reusable and then run instead" no
  longer holds before the start.
- Until the server refuses, an API or MCP client can still get the old re-run behaviour. The UI cannot, because
  the plan it builds no longer has an earlier row that executes.

## Where it lives

- The check: `start_gate` and `start_gates` (`packages/server/tamtree_server/run_plan.py:565`, `:632 @ b1afd9b3`), reason codes
  `GateReason` and `PlanGateOut` (`run_plan.py:131`, `:140 @ b1afd9b3`), counts from `recorded_steps` (`run_plan.py:395 @ b1afd9b3`).
- The endpoint: `StudioRunPlanOut.blocked` / `starts` (`packages/server/tamtree_server/studio.py:2980 @ b1afd9b3`), computed by
  `_plan_test_run(..., gate=True)` (`studio.py:2897`, `:3025 @ b1afd9b3`).
- The panel: the `run-plan-blocked` banner and the folded `run-plan-before-summary` line
  (`packages/frontend/src/editor/RunPlanPanel.tsx:358`, `:426 @ b1afd9b3`).
