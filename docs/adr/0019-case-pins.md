# ADR 0019 — A test case saved from a run pins every output and records the settings that made it

**Status** Accepted · **Decided** 2026-10-26 · **Accepted** 2026-10-26 (merged to `main` as `0ffd394c`) · **Partly supersedes** [ADR 0015](0015-test-case-keeps-its-settings.md) decision 2 (saving from a run keeps every setting as it ran, by default)

*Planned in the `2026-10-26-send-plan` planning subproject, alongside [ADR 0018](0018-send-plan.md). Citations
are pinned to `fdc65c18`, the branch commit they were written against, which `main` contains since the merge (`0ffd394c`).*

---

## Context

Prasad changed a Code step to `total = 1 + 20` with a test case picked, and Test step still produced
`sum: 20`. The case had been saved from a run with ADR 0015's default, keep every setting as it ran, so its
`overrides` held the old `1 + 19` and a test with the case ran that. The step panel showed the workflow's
`1 + 20`, editable. Nothing on screen said the test would run something else.

Overrides answered the wrong question. Someone who saves a run as a test case wants that run's data to test
against: its input, and the outputs of the steps they are not working on. They don't want a second copy of the
workflow's settings that silently wins over the one they are editing. And saving the same run failed outright
when the run had failed, because only steps that succeeded leave an output.

## Options

1. **Keep overrides as the default, and say so louder.** The case band already names it (`07909aff`). It keeps
   two sets of settings in play and still runs the one not on screen.
2. **Save no settings at all.** Each pinned output then has nothing to say what made it, so a pin that no longer
   matches the workflow looks the same as one that does.
3. **Pin every output and record its settings beside it, never run.** Chosen.

## Decision

1. **Saving from a run pins every step that succeeded** (`mock: "all"`, the default,
   `packages/server/tamtree_server/case_seeding.py:260 @ fdc65c18`). The trigger's items are the case's
   `trigger`. A failed or unreached step has no pin and runs. `keep_config` defaults to `"none"`: no overrides.
   The save dialog still offers every as-ran setting (`config_ran`) for a deliberate override.
2. **Each pin records the settings that made it** (`FixtureMock.recorded: {params, at_run, definition_hash}`,
   `packages/evals/tamtree_evals/fixture.py:78 @ fdc65c18`). The settings are effective (unset equals the
   manifest default). A record is shown, never run: a pinned step replays its output, and an unpinned step runs
   with the draft's settings.
3. **A pinned step's panel shows the record read-only.** Drift is the record against the draft's effective
   settings, derived each render and never stored, so a change from the Composer, a teammate or another case
   shows up the same way.
4. **Edit is one explicit confirm.** It lists what differs, names the pinned steps after it that use its output
  , which are unpinned with it, and says edits change the workflow, not the case. **Use my draft settings**
   unpins them and drops any settings the case kept for them, which would otherwise still win over the draft's. **Put these settings back in the draft** restores the record, so the pin is valid again.
5. **Unpinning keeps the recording** (`replay: false`). Until the step is tested, the Output pane shows the
   recording ("Recorded · not replayed"); Compare sets a new output against it, and Pin again replays it or
   re-records from the output on screen. A pin that replays is the Output pane's output too.
6. **An Evals run replays a recorded pin only on a step that sends something, or one marked Keep in Evals**
   (`in_evals`; `replayed_in_evals`, `packages/server/tamtree_server/case_seeding.py:362 @ fdc65c18`, used
   by `EvalGateway.create_case_run`). Otherwise a case pinned end to end passes its checks by reading its pins
   back. A stub with no record (hand-written, or moved from the draft) was chosen deliberately and always
   replays. The editor replays every pin. The case page says how many steps Evals tests.
7. **Existing cases are not migrated.** Their overrides were chosen in the save dialog and stay valid, and
   their stubs have no record, so decision 6 leaves them as they ran.

## Consequences

- ADR 0015 decision 2's default no longer holds: a case saved from a run keeps no overrides unless the user
  chooses some. Its other decisions (overrides as the case's own settings, `case_issues`, refusal on any issue)
  stand. ADR 0015 is marked partly superseded by this record.
- `FixtureMock` gains three optional fields, each left out of stored JSON while unset, so older stubs and
  exported case files read unchanged. `schemas/EvalSuite.schema.json`, the `/v1` snapshot and `clients/` were
  regenerated. The fixture is not part of the plugin SDK, so `CONTRACTS_VERSION` is unchanged.
- A case's Evals result now depends on whether each pinned step sends something, which a node's `safe_when`
  can change with its params. The case page states the count so the effect is visible.
- Suggested checks at save time read past pins Evals won't replay, so they land on the step that produced the
  output more often than before.
