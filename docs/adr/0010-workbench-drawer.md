# ADR 0010 — The workbench drawer replaces the compact step panel

**Status** Accepted · **Decided** 2026-10-21 · **Accepted** 2026-10-23 (merged to `main` as `702149e4`)

*Planned in the `2026-10-21-step-workbench` planning subproject. Citations in Context describe the code
this changed and are pinned to `b464b1c6`. The code that implements the decision is pinned to the merge,
`702149e4`: the panes and their spines in `packages/frontend/src/editor/steppanel/StepWorkbench.tsx:644 @ 702149e4`,
the spine width in `packages/frontend/src/editor/steppanel/workbench-layout.ts:18 @ 702149e4`.*

---

## Context

A step opens today in a floating side panel whose form is designed for 360–560 px
(`packages/frontend/src/editor/inspector-layout.ts:69 @ b464b1c6`, `INSPECTOR_FORM_MIN_PX` /
`INSPECTOR_FORM_MAX_PX`). To fit, input and output data were taken out of every action step's panel
(`packages/frontend/src/editor/steppanel/InputCard.tsx:1 @ b464b1c6`), and the only full workbench is the
Code step's ⌘E workspace (`packages/frontend/src/editor/steppanel/CodeWorkspace.tsx @ b464b1c6`). A
double-click on a tile opens the panel (`packages/frontend/src/editor/FlowCanvas.tsx:5819 @ b464b1c6`,
`onNodeDoubleClick` → `openNodePanel`); a single click only selects, on purpose, so clicking, dragging and
highlighting tiles never pops a panel open.

The plan first kept both surfaces: the compact panel for quick edits, and the bench for real work.
That means two places to configure a step, two footers with Test step and Continue from here, and two
layouts for every node type's params to keep in step.

## Options

1. **Two surfaces**: the compact panel stays (single click or double-click), and the bench opens with ⌘E.
2. **Bench only, as a modal over the editor.**
3. **Bench only, as a drawer** sliding in from the right over the canvas, with each of its three panes
   collapsible.

## Decision

**Option 3.** There is no compact panel. A step opens in the **workbench drawer**:

- **Opening:** double-click a tile, Enter on a selected tile, the context menu's *Open*, or ⌘E. A single
  click selects and opens nothing, as today.
- **Size:** it covers **88 % of the editor's width** (minimum 960 px; full width below 1100 px). The remaining
  strip shows the canvas, dimmed. The canvas pans so the open step's tile sits in that strip, and it follows
  the step rail as you move between steps. Clicking the strip or pressing Esc closes the drawer. 88 % rather
  than 90 % or 100 % because at 1440 px it leaves ~170 px of canvas: wide enough to see the tile and its
  neighbours, which is what keeps you oriented while the step rail moves you along.
- **Panes:** Input · Settings · Output. Each collapses to a 40 px spine that keeps its name and a one-line
  summary ("5 items", "✓ 412 ms"). ⌘1 / ⌘2 / ⌘3 toggle them; at least one stays open. The layout is
  remembered per user.
- It is a drawer, not a modal: the editor toolbar (Test with, Publish) stays reachable above it.

## Consequences

- Every node type's params render in the Settings pane. The `step-panel-params` skill's benchmark (Set
  Fields / Code) now describes that pane, and the 360 px form constraints go.
- The compact panel's parts move into the drawer: `DataStrip` and trigger fixtures into Input, the pinned
  output strip into Output, `StepRunBanner` into Output, and `StepPanelFooter`'s buttons into the drawer
  header. The plan's task 5.4 changes from "tidy the compact panel" to "retire it".
- Code's ⌘E workspace stops being a special case: it is the drawer with a code editor in Settings.
- Small edits (rename a step, flip a toggle) now cost a larger surface. Accepted: collapsing Input and Output
  gives a Settings-only view, and the subproject's B2 moderated test checks it.
- Decisions D2, D5 and D6 of the subproject's overview are amended: there is one step surface, not two.
