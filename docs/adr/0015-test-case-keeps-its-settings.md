# ADR 0015 — A test case keeps the step settings it chooses, and refuses to run when it no longer fits

**Status** Accepted · **Decided** 2026-10-23 · **Accepted** 2026-10-23 (merged to `main` as `fb9f06b6`) · **Partly superseded by** [ADR 0019](0019-case-pins.md): a case saved from a run pins its outputs and keeps no settings by default
· **Narrows** ADR 0013, which stays Accepted.

*Planned in the `2026-10-23-test-case-configuration` planning subproject. The code that implements the decision is
pinned to `fe2506c9`: the kept settings in `packages/server/tamtree_server/case_seeding.py:186 @ fe2506c9`
(`kept_config`), the check in `packages/server/tamtree_server/case_issues.py:161 @ fe2506c9` (`case_issues`), the
refusals in `packages/server/tamtree_server/studio.py:1962 @ fe2506c9` and
`packages/server/tamtree_server/evalgateway.py:347 @ fe2506c9`, and the editor in
`packages/frontend/src/editor/use-case-step-config.ts:49 @ fe2506c9`.*

---

## Context

A run now carries the definition it executed (`GET /api/runs/{id}/definition`). A case saved from a run kept its
trigger, stubs and basis, but none of the settings the run's steps ran with. A rerun therefore used whatever the
workflow had by then, and the expected output (taken from the run) could fail for reasons that had nothing to do with
a regression. flow-test-management had ruled "never copy every setting, or a case stops seeing draft edits".
That made one trade-off for every user.

Separately, a case written earlier could name a step that was gone, a setting that was renamed, or a stub on a
port that no longer existed. It ran and failed partway, or (for a renamed setting) silently tested something else.

Evals are one of the product's strongest features (Prasad, 2026-10-23), so the user should decide the trade-off,
and the product should explain every incompatibility.

## Decision

1. **The case's own settings are `FlowFixture.overrides`, and what is absent follows the workflow.** No new
   storage shape. A step or setting the case doesn't keep is read from the definition the case runs against.
2. **Saving from a run keeps every setting as it ran, by default** (`keep_config: "all"`). The user can narrow it
   to only what differs from the workflow now, to nothing, or to any mix per step and per setting, in the save dialog
   and later in the case editor. Settings are compared as they run: unset equals the manifest default. A step that
   is gone, or is another kind of step now, keeps nothing.
3. **`basis.steps` records each named step's node type**, so "same step, settings changed" can be told apart from
   "this id is another kind of step now".
4. **One check, `case_issues`, decides whether a case fits** the definition it runs against: step removed, step
   type changed, kept setting unknown or invalid (by type, static options, and the step's own rules via the engine's
   `check_step_params`), stub on a missing port, undeclared variable. Each issue carries a one-click fix. It is
   reported wherever a case is loaded: the test list, the case editor, Test with, and import.
5. **Any issue refuses the run.** Editor runs answer 409 `case_incompatible`. An eval run fails the case with the
   reason and creates no run (`CaseRunRefused` on the `EvalGateway` seam; `None` keeps its old meaning).
   `basis_changed` ("the workflow changed since") is information, not an issue, or every draft edit would block every
   case.

6. **A loaded case's settings are edited where they apply.** With a case loaded in the editor (Test with, or the
   Default case), a step it keeps settings for shows them in the step panel, and edits there change the case, not
   the workflow. A band says whose settings the panel edits, and offers the way across: "Use the workflow's
   settings" or "Keep these settings in the test case". It is off while a past run is viewed (ADR 0014).

## Consequences

- A case saved from a run reproduces that run by default. Later workflow edits don't reach it until the user hands
  settings back to the workflow ("Use the workflow's settings", "Follow the workflow for everything").
- Cases saved from runs hold more data (every setting of every step), which makes exported files longer. The test
  list summarises a step that keeps more than three settings as a count.
- An incompatible Default case now blocks a plain Run in the editor until it is fixed. Test with marks the case and
  offers the fixes.
- The API and worker must ship together (the activity reads `CaseRunRefused`), as with earlier fixture fields.
- Hand-written or older cases without `basis.steps` are still checked, by their settings alone.
