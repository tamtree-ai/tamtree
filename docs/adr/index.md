# Architecture decision records

An ADR records one decision that shapes the product: the context it was taken in, the options
weighed, what was chosen and what follows from it. Behaviour is specified in
[the architecture](../architecture.md). An ADR explains *why* a part of it is the way it is.

## Conventions

- **Numbered `NNNN-<slug>.md`**, in the order they are accepted. The number is the record's
  identity. A planning subproject's local label (`D1`, `D2`, …) never appears here.
- **Immutable once accepted.** A reversal is a new ADR, plus a changed `Status` line on the old
  one (`Superseded by ADR NNNN`). The old record is never edited otherwise, and never archived.
  The one exception is redacting the name of a particular deployment or private repository, which
  the core may not name (see the architecture, §8); the decision itself stays word for word.
- **Code citations are pinned** as `path:LINE @ <sha>`, so they stay true after the code moves.
- **No links out of `docs/`.** The docs site (`tamtree-ai/tamtree-docs`, which copies this folder
  in at build time) builds under `mkdocs --strict`, which fails on them.
  Refer to planning material by its folder name in plain text.
- ADRs are promoted here when the subproject that wrote them merges to `main`.

## Index

| ADR | Decision | Status | Accepted |
|---|---|---|---|
| [0001](0001-v1-append-only.md) | The `/v1` run contract is append-only, not frozen | Accepted | 2026-09-26 |
| [0002](0002-app-identity.md) | App identity: BFF now, end-user tokens later | Accepted | 2026-09-26 |
| [0003](0003-protocol-choice.md) | REST + SSE + webhooks; no new protocol | Accepted | 2026-09-26 |
| [0004](0004-kernel-never-published.md) | The kernel is never published; only contracts ship | Accepted | 2026-09-27 |
| [0005](0005-step-suspension.md) | A step waits for an outside event by suspending in the workflow, not in an activity | Accepted | 2026-10-03 |
| [0006](0006-bedrock-aws-role.md) | A Bedrock model may reach the customer's AWS through a role Tamtree assumes; Tamtree never signs the call itself | Accepted | 2026-10-05 |
| [0007](0007-digest-workflow-per-key.md) | A digest batches items across runs with one Temporal workflow per key | Accepted | 2026-10-09 |
| [0008](0008-credential-setup-steps.md) | A credential type declares its setup as steps; computed guidance comes from a setup provider | Accepted | 2026-10-10 |
| [0009](0009-oauth-vendor-params.md) | An OAuth credential type may rename the client id, and token refresh is serialized per credential | Accepted | 2026-10-12 |
| [0010](0010-workbench-drawer.md) | The workbench drawer replaces the compact step panel | Accepted | 2026-10-23 |
| [0011](0011-ephemeral-step-tests.md) | Test step is ephemeral; Continue from here is a run | Accepted (partly superseded by 0013, 0018) | 2026-10-23 |
| [0012](0012-pin-output.md) | "Pin output" is the one control for reusing an output, stored as case data | Accepted | 2026-10-23 |
| [0013](0013-whole-flow-test-cases.md) | A test case tests the whole flow, and is a file a person can write | Accepted (narrowed by 0015) | 2026-10-23 |
| [0014](0014-past-output-next-to-its-config.md) | A past output is only ever shown next to the configuration that produced it | Accepted (partly superseded by 0020) | 2026-10-23 |
| [0015](0015-test-case-keeps-its-settings.md) | A test case keeps the step settings it chooses, and refuses to run when it no longer fits | Accepted (partly superseded by 0019) | 2026-10-23 |
| [0016](0016-draft-history.md) | The draft keeps its history; an autosave is never the only copy | Accepted | 2026-10-24 |
| [0017](0017-version-clarity.md) | The screen names the definition; restore never publishes; one editor at a time; versions can be deleted with their runs | Accepted | 2026-10-25 |
| [0018](0018-send-plan.md) | Every editor run shows and confirms what it will send; one send setting shared by all run buttons | Accepted (partly superseded by 0020) | 2026-10-26 |
| [0019](0019-case-pins.md) | A test case saved from a run pins every output and records the settings that made it | Accepted | 2026-10-26 |
| [0020](0020-resume-plan.md) | Every run shows its plan first; each step has one source, sending among them; a changed step's past output is shown and explained | Accepted (amended by 0021) | 2026-10-30 |
| [0021](0021-continue-requires-inputs.md) | Continue and Start at never run a step before their start | Accepted | 2026-10-30 |
| [0022](0022-mcp-authoring-surface.md) | The MCP authoring surface is a facade over `/v1`: no authority of its own, a key never exceeds its owner, secrets never pass through the model | Accepted | 2026-10-30 |
| [0023](0023-builtin-tools-are-native-specs.md) | Built-in tools are synthetic native specs bound by the harness, not catalog rows | Accepted | 2026-11-02 |
| [0024](0024-crew-agents-are-workspace-agents.md) | Every agent in a crew is a workspace agent; enforced at publish, not at save | Accepted | 2026-11-04 |
| [0025](0025-crew-step-mode.md) | A crew runs one model call per activity; the workflow runs its tools and members | Accepted | 2026-11-09 |
| [0026](0026-code-execution-is-built-in.md) | Code execution (Code node, `code_run`) is built in and never runs on the App Runtime; hosted runs it too | Accepted | 2026-11-11 |
| [0027](0027-authorization-grants.md) | Access is decided from one permission catalogue; a policy supplies grants and only the core evaluates them | Accepted (amended by 0028) | 2026-11-16 |
| [0028](0028-project-scoped-access.md) | Flows and runs belong to projects; a partial holder is checked on every target, listing and body | Accepted | 2026-11-16 |
| [0029](0029-search-index-table.md) | Global search reads one trigger-maintained index table in Postgres, with access applied at read time | Accepted | 2026-11-18 |
| [0030](0030-fsl-core-apache-perimeter.md) | The core is licensed FSL-1.1-ALv2; a perimeter (SDK, clients, widget, examples, plugins, schemas) is Apache-2.0 | Accepted | 2026-11-27 |
