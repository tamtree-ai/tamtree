# ADR 0014 — A past output is only ever shown next to the configuration that produced it

**Status** Accepted · **Decided** 2026-10-23 · **Accepted** 2026-10-23 (merged to `main` as `b16f3800`) · **Partly superseded by** [ADR 0020](0020-resume-plan.md): a changed step's past output is shown and explained, not withheld

*Planned in the `2026-10-23-run-view-modes` planning subproject. Citations in Context describe the code this
changed and are pinned to `cb9697d4`. The code that implements the decision is pinned to `336f593c`; the drawer
keeping its mode across the view→draft remount, to `6c911e31`.*

---

## Context

With a past run selected, the editor bar read "Test with **Run #ccbc70**", then the run chip, then **Save**. Behind
it, the canvas was the **draft** with the run painted over it: Step Workbench G10 compared the draft with the run's
snapshot and flagged the steps changed since (`packages/frontend/src/editor/FlowCanvas.tsx:2400 @ cb9697d4`). The
step panel showed the run's output for a changed step under a warning.

That misled in three ways:

- **Output next to a configuration that never produced it.** Edit a step, save it, open an older run, and the
  panel shows the new settings above the old output. The reader asks how this configuration produced that output.
  It didn't.
- **Save next to an immutable run.** A flow has one draft. Save always writes that draft, never the run, and
  opening a run of v3 never brings v3 back. Beside the run's name, a bare Save read as saving the run, or editing
  its version.
- **Steps that vanished or were added since the run.** A deleted step lost its results along with its tile; a new
  step showed nothing.

Runs do record what they ran: `GET /api/runs/{id}/definition` serves the published version, or the draft snapshot
taken when a test run started. The only gaps are runs from before snapshots existed and runs of a pruned version.

## Options

1. **Read-only only.** A run is only ever viewed; every change goes through a test case (ADR 0013). Honest, but too
   slow for debugging.
2. **Labels only.** Keep the overlay, reword it. The overlay still puts old output next to new settings.
3. **Two modes, with a validity rule**: view a run as it ran; on the draft, use a run's data only where it is
   still valid.

## Decision

Option 3. **A past output is only ever shown next to the configuration that produced it.**

| | **Viewing a run** | **The draft, with a run's data** |
|---|---|---|
| URL | `?run=<id>` (the default for every link) | `?run=<id>&mode=edit` |
| Canvas | The run's own definition, read-only | The one draft, editable |
| A step's output | The run's, always consistent | The run's only if the step and everything before it are unchanged since; otherwise withheld, with "Test step" |
| Header | Chip `#id · vN · Read-only · status`; **Save as test case** in Save's slot | Test with names the run as the data; Save saves the draft |
| From the chip ▾ | Edit the draft with this data · Re-run on the draft | View this run as it ran |

- **Read-only is enforced twice.** The canvas refuses edits at the guards the Composer's soft freeze already used
  (`packages/frontend/src/editor/FlowCanvas.tsx:1780 @ 336f593c`), the step panel is inert, and the Composer and
  edit toolbar are not offered. The page also withholds every callback that writes the draft or starts a run
  (`packages/frontend/src/pages/FlowEditorPage.tsx:1126 @ 336f593c`), so a run's graph can never reach the draft.
- **Validity on the draft.** A step changed since the run, or downstream of one, is not painted with the run's
  outcome (`FlowCanvas.tsx:3151 @ 336f593c`). The step panel withholds that output and says why
  (`packages/frontend/src/editor/steppanel/StepWorkbench.tsx:282 @ 336f593c`). A Test step attempt still shows as
  before: it was produced by the current settings.
- **Save as test case while viewing** (`FlowEditorPage.tsx:1099 @ 336f593c`): a finished run can always be kept as
  a case, from the slot where Save would be. It is not offered for a crew, which has no whole-flow test cases.
- **Leaving view restores the unsaved draft**, not the server copy (`FlowEditorPage.tsx:1116 @ 336f593c`).
- **A run with no definition on record** is still viewed: its steps without a canvas, never refused.
- **Re-run runs the draft** on the run's data. A past definition is never run again: that would need a server
  change, and the run page deliberately offers no re-run either.

## Consequences

- Reverses the G10 overlay for viewing, and narrows it on the draft: the "changed since run" flag now explains why
  an output is missing, never excuses a mismatched one.
- No server or `/v1` change; `CONTRACTS_VERSION` untouched.
- Viewing a run and returning reloads the canvas, so undo history and selection reset. Unsaved draft edits
  survive; child-flow drafts edited inside frames don't, unless saved (autosave usually has).
- The run drawer is still the run's record and shows every step's real I/O, whichever mode the canvas is in.
- ADRs 0010–0013 assume nothing about the overlay; none changes status.
- Not here: hiding Save altogether while autosave is on. It would remove the flush ~20 tests and e2e specs rely on.
