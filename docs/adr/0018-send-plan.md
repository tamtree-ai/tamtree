# ADR 0018 — Every editor run shows and confirms what it will send; one send setting per step, shared by all run buttons

**Status** Accepted · **Decided** 2026-10-26 · **Accepted** 2026-10-26 (merged to `main` as `0ffd394c`) · **Partly supersedes** [ADR 0011](0011-ephemeral-step-tests.md)'s step-panel mode menu (Dry run / Send for real / Use pinned output) · **Partly superseded by** [ADR 0020](0020-resume-plan.md): sending is one of a step's sources in the run plan, not a mode with its own control and confirm

*Planned in the `2026-10-26-send-plan` planning subproject. Citations in Context describe the code this
changed and are pinned to `68881f0f`, the `main` this branch started from. Citations in Decision are pinned
to `9f969d08`, the branch commit they were written against, which `main` contains since the merge (`0ffd394c`).*

---

## Context

A run failed at `s3_put_object_1` with "An internal error occurred". It was a "Continue from here" from
`topic` in the step panel's **Dry run** mode, so the text-to-speech step built its request, sent nothing,
and handed on no audio file. Nothing on screen said the run was a dry run.

The editor had five run buttons and three rules for which side-effecting steps really sent. The toolbar's
Run was live with no confirm. Run again and Run from here were live too. Test step and Continue from here
read the step panel's mode menu, where "Send for real" made only the starting step live
(`live: [nodeId]`), so every later step stayed dry. The architecture said a plain Run "is live behind the
run plan's confirm"; no such confirm existed outside the step panel.

The server already had what was needed. `RunOptions.dry_run` plus `RunOptions.live` is honoured per step by
`side_effect_mode` (`packages/engine/tamtree_engine/graph.py:540 @ 68881f0f`), and a test case carries
`fixture.live`. Only the editor collapsed it to "all" or "one". And `supports_dry_run` was a promise the
engine trusted: a node that declared it but called out anyway would send for real while the editor said
"Dry run".

## Options

1. **Keep a mode per button**, and add a confirm to the toolbar's Run.
2. **One send setting per step, shared by every run button**, shown and confirmed from the run plan.
3. **Make every editor run live behind a confirm**, and drop dry runs from the editor.

## Decision

**Option 2.**

- **One setting.** Each side-effecting step is Dry or Live. The setting is per flow, in the browser
  session, and defaults to all dry. Every editor run sends `dry_run: true` with that `live` list
  (`packages/frontend/src/editor/send-plan.ts:101 @ 9f969d08`, `withSendPlan` at `:186`). A picked test
  case's `fixture.live` stands in for it, and changing it then edits the case. It is never stored in the
  draft, so one author's choice does not apply to a collaborator.
- **Know before you press.** A Sends control beside each run action shows the mode and, open, that
  button's run plan: every step it will run, each send with a Dry | Live switch and where it reaches
  (`PlanStepOut.target`, from a node's optional `describe_target(params)`), and which steps will get a
  dry step's placeholder (`PlanStepOut.fed_by_dry_run`,
  `packages/server/tamtree_server/run_plan.py:78 @ 9f969d08`). Hovering a run button paints the same plan
  on the canvas. The run buttons say the mode in their label.
- **Confirm when something will really send, or cannot dry-run.** One dialog for every run button
  (`packages/frontend/src/editor/SendConfirmDialog.tsx:155 @ 9f969d08`). It asks once per live set per
  session, and always for a step that cannot dry-run, which would stop the run.
- **Say it while it runs.** A banner on the canvas states the run's mode and glows while the run goes;
  steps show **Dry run** or **Sent** afterwards.
- **Dry run is enforced.** In a dry run, a step's HTTP client refuses any method but GET, HEAD and
  OPTIONS unless the call is marked as a credential exchange
  (`packages/plugin-sdk/tamtree_plugin_sdk/http_client.py:315 @ 9f969d08`), and a contract test drives
  every node that declares `supports_dry_run`
  (`packages/nodes/tests/test_dry_run_contract.py @ 9f969d08`).
- **Use pinned output** moves from the mode menu to Test step's menu: it is where data comes from, not
  whether anything sends.

## Consequences

- The toolbar's Run is no longer live by default. A run that sends must be chosen and confirmed.
- A step set Live from its panel stays Live for the toolbar's Run in the same session. The control and the
  Run label show it; the dialog does not ask again for the same live set.
- The social upload nodes (YouTube, Instagram, Facebook, TikTok) and Cloud Function do not support dry
  runs and were left that way: a dry run that reaches one is refused there, and every surface says so
  before the press. Giving them dry-run support is a separate decision.
- `CONTRACTS_VERSION` 2.10.0 → 2.11.0 (additive): `describe_target`, `AUTH_REQUEST`, `DryRunSendError` and
  `SafeHttpClient(dry_run=)`. A plugin that makes a non-GET credential call while building a dry-run
  request must mark it, or that dry run fails.
- Published runs are never guarded, and eval runs keep `simulate`, unchanged.
