# ADR 0020 — Every run shows its plan first; each step has one source, sending among them; a changed step's past output is shown and explained

**Status** Accepted · **Decided** 2026-10-28 · **Accepted** 2026-10-30 (merged to `main` as `22d05ef8`) · **Partly supersedes** [ADR 0014](0014-past-output-next-to-its-config.md) (a changed step's output is withheld) and [ADR 0018](0018-send-plan.md) (the send setting is a mode with its own control and confirm) · **Amended by** [ADR 0021](0021-continue-requires-inputs.md) (steps before the start point)

*Planned in the `2026-10-28-resume-plan` planning subproject (design v5 there). Citations in Context are pinned to
`2b143d09`, the `main` the branch started from; citations of the new code are pinned to `425d9db9`, the branch
commit they were written against.*

---

## Context

StickStage run `#e8f61d` failed at `render` after a 30-minute wait. Afterwards the author changed Settings
`quality` from `final` to `draft` so the render fits the time limit, then pressed Continue from Render. It reused
Settings' recorded output, so Render got `final` again and the edit did nothing. Nothing on screen said so.

Four things combined to cause that:

- **Reuse is all-or-nothing.** With `source_run_id`, `scoped_plan` makes every step the past run recorded stand
  in for itself unless it is the start step or downstream of it
  (`packages/engine/tamtree_engine/graph.py:451 @ 2b143d09`). One upstream step can't be re-run while the rest
  are reused.
- **Reuse ignores edits.** A step changed since the run is still reused.
- **The editor hid the data being reused.** Run view modes W3 (ADR 0014) withholds a changed step's recorded
  output ("Changed since run #x") without naming the change, while the server feeds that same output downstream.
- **Sending was a second, separate mode.** ADR 0018 gave each sending step a flow-wide Dry | Live setting, edited
  from a Sends control and confirmed in its own dialog. A dry step's placeholder then flows into every later step.
  That is how 0018's own incident happened, and why `#e8f61d` had every sender set Live by hand.

The plan view was a hover sentence (`planSummary`) and a canvas tint, with nothing to choose.

## Options

1. **Keep the model, fix the defect.** Re-run changed steps automatically on Continue from here; keep W3 and the
   Sends control.
2. **A resume dialog for failed runs only.** Choose Reuse | Run again per step; everything else unchanged.
3. **One run panel for every run, with one source per step.** Every run opens its plan beside the canvas. Each
   row picks exactly one source: Reuse run #x · Test case data · Run · Send · Preview only · Stop before. Only the
   panel's button runs. The step panel shows a changed step's recorded output and says what changed.

## Decision

**Option 3.** Option 1 decides silently for the user: re-running a changed LLM or TTS step costs money, and
reusing it gives the wrong answer, and the right choice depends on the step. Option 2 adds a third place where
"what will this run do" is answered, alongside the Sends control and the hover sentence.

- **Every run shows its plan first.** The toolbar's **Run…**, a step's **Continue from here** and **Resume
  from <step>** open the same panel. They differ only in the preset Start at. Test step shows the plan as one
  inline line and opens no panel. A condition the user can't see never decides whether the plan appears.
- **The plan docks beside the canvas.** It sits in the right panel column, never in a modal. Rows and nodes
  select each other through the canvas's existing focus. Expression references draw dashed while the panel is open.
- **One source per step, sending among them.** Each row lists only what is possible for that step and
  names the reason for anything missing. **Preview only** is today's dry run: it builds the exact request and sends
  nothing, and the steps after it get an empty result. There is no Blocked state: a step that can't preview doesn't
  list Preview. The engine keeps `RunOptions.dry_run` / `live`, compiled from the rows, and gains `rerun` and
  `stop_before` in `scoped_plan` / `load_execution_plan`.
- **Defaults are cheap and honest.** Before the start point every recorded step Reuses, changed or not, and
  the row offers no picker: the run starts later, so the steps before it are not the user's to choose (to run a
  changed step again, start there). With a test case it uses the case's data; with nothing recorded it Runs, and
  a sending step with nothing recorded gets **no default**: the run button stays disabled until the user picks.
  Send is never a default before the start point. After it, a sending step defaults to Preview only if it can
  preview, else to Stop before.
- **Plan → progress → result in one panel.** After Run, the rows show live status and then the result. A
  failed row offers Resume from here. The run drawer keeps the run history.
- **A changed step's past output is shown and explained (reverses ADR 0014's withholding).** The Output pane
  shows the recorded output dimmed and labelled with its run, lists the changed fields ("quality final → draft"),
  and names a changed step that feeds it. It offers Test step and Revert to run's settings
  (`StaleRunNotice`, `packages/frontend/src/editor/steppanel/StepWorkbench.tsx:1795 @ 425d9db9`). The
  canvas still flags the step, and its validity is still never painted with the run's outcome. Only the
  withholding is reversed.
- **A run is called a run.** "Test", test data and the flask icon belong to test cases.
- **The run records where each output came from.** `run_steps` gains `source` (recorded · case · pinned),
  `source_run_id` and `stale`. Whether an executed step sent or previewed stays on `run_steps.sent.dry_run`, so
  there is no `dry_run` column. The run page and the run panel's result name the run a reused step came from, and a
  test case saved from the run records a reused pin as made by that run, with its settings.

## Consequences

- The Sends control and its presets, the Blocked state, `SendConfirmDialog`, the footer's Run from here and the
  hover plan sentence are removed. The panel is the send confirm, so the separate confirm is gone.
- The toolbar's Run becomes a toggle that opens the panel. Running takes one more key press (⌘↵ ↵), in exchange
  for never running a plan the user hasn't seen.
- `/v1`: `/run-plan` and the test-run body gain `rerun` and `stop_before`. `PlanStepOut` gains `options`,
  `changed`, `input_changed`, `recorded_cost`, `recorded_dry_run`, `default` and `needs_choice`. The change is
  additive and touches no plugin surface, so `CONTRACTS_VERSION` is unchanged; the `/v1` snapshot and clients are
  regenerated.
- Migration `1792700000` adds the `run_steps` provenance columns. Older runs read as `source` unknown.
- A re-run step must not re-trigger covered downstream steps. `scoped_plan` takes `rerun` and `stop_before`
  (`packages/engine/tamtree_engine/graph.py:452 @ 425d9db9`), with engine tests on StickStage's shape.
- A picked test case's `fixture.live` no longer reaches Test step, which sends only on its own Send choice; the
  server still unions it into a run's `live`.
- Reuse availability is read from the source run's succeeded `run_steps` rows, not the object store, so an output
  that has expired can be listed as reusable and then run instead.
