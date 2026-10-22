# ADR 0012 — "Pin output" is the one control for reusing an output, stored as case data

**Status** Accepted · **Decided** 2026-10-21 · **Accepted** 2026-10-23 (merged to `main` as `702149e4`)

*Planned in the `2026-10-21-step-workbench` planning subproject. Citations in Context describe the code
this changed and are pinned to `b464b1c6`. The code that implements the decision is pinned to the merge,
`702149e4`: the control in `packages/frontend/src/editor/steppanel/CaseControls.tsx:251 @ 702149e4`.*

---

## Context

A pin exists to **avoid expensive calls while testing**: an LLM, agent or paid-API step is run once, its
output (in the expected shape) is pinned, and later tests reuse it instead of calling again. Today a pin can
only be copied from a run that succeeded, and it can't be typed or edited
(`packages/frontend/src/editor/steppanel/PinnedOutputStrip.tsx @ b464b1c6`). The plan moves test data into
eval cases: a case's `fixture.mocks` stands in for a step's output, and pins are migrated into a **Default**
case. The plan's review proposed renaming the bench's Pin to "Mock in case". Accepted, with the condition
that the control be **obvious** in use.

## Options

1. **Two words:** "Pin" on the bench, "Mock this step" in test cases.
2. **"Mock in case"** everywhere.
3. **"Pin output"** everywhere, stored as the case's mock.

## Decision

**Option 3.** One word in the product: **Pin**. "Mock" survives only in the data model (`fixture.mocks`).
Two names for one thing is the confusion the plan already removed for the run buttons, and "Pin" is the
word builders know from n8n and from Tamtree itself.

The control:

- **Where:** the Output pane header, as a button with a pin icon and text: **Pin output**. Not icon-only.
- **Says why:** its tooltip and the line under it give the saving, from the step's last cost:
  *"Later tests reuse this output instead of calling Claude Sonnet: saves about $0.004 and 3 s each time."*
- **Picks what to pin** (split button ▾): this attempt's output · edit as JSON · from a past run · type it.
  An edited pin is validated against the step's output contract, with a warning on a shape mismatch.
- **Pinned state is visible everywhere:** a filled pin and a **Pinned** chip in the Output pane with
  **Edit** and **Unpin**; a pin badge on the canvas tile; "pinned, won't run" in the run plan and on the step
  rail.
- **Testing a pinned step itself** runs it for real (that is how a pin is refreshed); only *other* steps
  reuse the pin. The run plan says so.

Where it is stored:

- With a **test case** selected in Test with, the pin is that case's `fixture.mocks[step]`.
- Otherwise it goes to the flow's **Default** case, created on the first pin, and applies whenever no other
  case is selected, including when a past run is: a pin wins over the run's recorded output, as it does today.
- The test-mode menu's "Use a mock" becomes **Use pinned output**.

## Consequences

- The plan's "Mock this step" and pin-migration tasks use this vocabulary and storage.
- A designer pass on the Output pane header is needed: the pin control sits beside Save as test case, and
  the two must not read as one action.
- Pins become editable as a side effect of being case data.
