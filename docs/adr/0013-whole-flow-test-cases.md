# ADR 0013 — A test case tests the whole flow, and is a file a person can write

**Status** Accepted · **Decided** 2026-10-23 · **Accepted** 2026-10-23 (merged to `main` as `7a1bb29f`) · **Narrowed by** [0015](0015-test-case-keeps-its-settings.md) (how a case saved from a run holds configuration)

*Planned in the `2026-10-23-flow-test-management` planning subproject. Citations in Context describe the
code this changed and are pinned to `10c1434b`. The code that implements the decision is pinned to
`f37c5834`: the fixture in `packages/evals/tamtree_evals/fixture.py:81 @ f37c5834`, the guard in
`packages/server/tamtree_server/case_seeding.py:85 @ f37c5834`, and the file routes in
`packages/server/tamtree_server/evals_api.py:1037 @ f37c5834`.*

---

## Context

The step workbench saved test cases from a bench attempt: one step, its input and its output
(`POST …/cases/from-attempt`, ADR 0011), stored as a `FlowFixture` scoped to that step
(`packages/evals/tamtree_evals/fixture.py @ 10c1434b`). What builders asked for is different: run the
**flow** under different **inputs and configurations** and check it gives the **expected output**. A case
for one step can't say that, and nothing let a case change a step's settings (a model, a prompt, a
threshold).

Builders also want to **write cases by hand**, many at a time, and move them between workspaces. The
`EvalSuite` resource already carried cases in template packages, but its published schema left a case's
fixture and checks as open objects, so a hand-written file was checked only when it was imported. Cases were
not exportable on their own at all.

Two traps showed up while planning. A case saved from a run stubs the run's side-effecting steps, and when
the **last** step is one of them, checks on the flow's output compare that stub with itself and always
pass. And a case never knew which version of the flow it was written against, so nothing could say the flow
had moved on.

## Options

1. **Keep step cases** next to whole-flow cases, and add configuration to both.
2. **Whole-flow cases only**, with configuration, saved from a run; files stay a template-package matter.
3. **Whole-flow cases only, as a file format of their own**: the `EvalSuite` YAML, typed, exported and
   imported per suite, with a template to start from.

## Decision

**Option 3.**

- **A test case tests the whole flow** from its trigger: `FlowFixture.scope` must be `flow`. It has an
  **input** (trigger items), a **configuration** (`variables`, and `overrides`: `{step: {setting: value}}`
  applied to the definition before it runs), **expected output** (checks on the flow's output or on a
  step), and **stubs** (pins: steps that don't run). Step and from-step cases are removed, existing ones
  included (migration `1792100000`), and so is `POST …/cases/from-attempt`. Test step and Continue from here
  remain for working on part of a flow; they are not test cases.
- **Saving from a run** stores the run's input, stubs its side-effecting steps, and suggests field-by-field
  checks. **A check never reads a stub:** when the step that produced the output is stubbed, the suggestions
  read the nearest step before it that really runs, and with none the case is said to have nothing under
  test.
- **A case records its basis**, the flow version and a fingerprint of the definition it was written against
  (`fixture.basis`; layout and notes don't count). A case still runs against the draft, or the published
  version for a gate; the basis only tells "the workflow changed since" apart, alongside steps and variables
  the flow no longer has.
- **The file format is the `EvalSuite` resource**, and its schema now describes a case's fixture and every
  check type. A suite exports as YAML (refused when the secret scan finds something; real data is allowed and
  the file says so) and imports by **case name**: the whole file is checked first, every problem names its
  case and field, a case with an existing name is replaced and others are added. A per-flow **template**
  names the flow's steps and variables in comments and is valid as it stands.
- **Saving a run's starting configuration is deferred.** Runs don't record the variables or overrides they
  started with, and copying every step's settings into a case would stop it seeing edits to the draft.

## Consequences

- ADR 0011's "saving a test case from an attempt" no longer holds; its Status line says so.
- Every fixture may carry `overrides` and `basis`, which an older worker's `FlowFixture` (extra=forbid)
  rejects: the API and the workers ship together.
- A case file round-trips through export, hand editing and import without loss, and a re-import replaces
  rather than repeats. Renaming a case in the file adds a new one.
- Recording a run's starting configuration needs a column on `runs`; until then a case saved from a run
  starts with the flow's default configuration.
