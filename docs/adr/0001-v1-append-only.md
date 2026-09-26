# ADR 0001 — The `/v1` run contract is append-only, not frozen

**Status** Accepted · **Decided** 2026-09-15 · **Accepted** 2026-09-26 (merged to `main` as `fcbb7c88`)

*Planned in the `2026-09-15-engine-api` planning subproject. Code citations are pinned to
`dd0c3634`, the `main` this decision was taken against.*

---

## Context

`StudioRunOut` (`packages/server/tamtree_server/studio.py:504-545 @ dd0c3634`) extends the public `RunOut`
with `flow_name`, `trigger_type`, `step_count`, `tokens_in`, `tokens_out`, `total_cost_usd`,
`trust_status`, `trace_id`, `error_details` and `output_ref`. Three of its comments give the
same reason for the split:

> *"On the Studio model, not `RunOut` — the /v1 run contract is frozen, and this is a
> trust-surface field, not part of what an API client was promised."*

> *"Studio-only for the same reason as `trust_status`: /v1 is frozen."*

> *"Studio-only, same reasoning as `trust_status`/`trace_id`: the /v1 `RunOut` contract is
> frozen."*

Read literally, "frozen" forbids **any** change to the shape. That is stricter than what the
architecture actually specifies:

- **§11.1** — *"the `/v1` schema snapshot is committed and diffed in CI (breaking-change
  detection)."* The gate detects **breaking** changes, not all changes.
- **§20.3** — contracts are semver-versioned and **append-only within a major**: new optional
  fields are fine; renames and removals follow the deprecation policy.
- **Practice** — a dozen shipped roadmap tasks regenerated the snapshot with the explicit note
  "additive": P8.7 (upload path + `AttachmentRef`), P9.7 (`WorkspacePatch.name` optional),
  P10.12 (the stream path), among others.

So the codebase holds two rules at once: a written one that permits additive growth, and a
convention in comments that forbids it. Nothing reconciles them, and the comments are what the
next person reads.

The comments were **right when written.** No API consumer existed to ask for these fields, and
putting a studio-shaped field on a public contract is a liability you cannot take back. That
premise has changed: the `2026-09-15-engine-api` subproject exists precisely because apps now sit on
`/v1`, and the first two questions such an app asks are *"what did this run cost"* and *"what
did it produce"* — both answerable only from `StudioRunOut` today.

## Options

1. **Keep `/v1` immutable; put app needs on a new surface** (`/v2`, or an `/app` prefix).
   Honest to the comments, but it forks a contract that has one consumer shape, doubles the
   snapshot/client-generation machinery, and strands the existing generated clients.
2. **Widen `RunOut` additively** under the §20.3 rule that already governs it, and record which
   fields deliberately stay studio-only.
3. **Move everything across**, making `StudioRunOut` a thin alias. Simplest to write, worst to
   live with: it publishes guardrail vocabulary and OTel ids as public contract, and those are
   the fields most likely to churn.

## Decision

**Option 2.** `/v1` is **append-only within its major version**, not immutable. Adding an
optional, defaulted field to a `/v1` response is permitted and is not a contract break. The
committed snapshot's job is to catch removals, renames, type narrowings and newly-required
fields — and a purely additive diff, read by a human before it lands, is the evidence that the
rule was followed rather than used as cover.

**Moving to `/v1`:**

| Field | Why it is public |
|---|---|
| `tokens_in`, `tokens_out`, `total_cost_usd` | "What did this cost" is the first question any app-on-top asks. Already written on the run row by `record_run_status` (`packages/server/tamtree_server/runstore.py:240-248 @ dd0c3634`); withholding it forces clients to re-sum steps and get a different number. |
| `output_ref` | Paired with `GET /v1/runs/{id}/output`. Without it an app cannot tell "produced nothing" from "not finished". |
| `trigger_type` | An app showing a mixed run list needs to know which runs it started. |

**Staying studio-only, deliberately:**

| Field | Why it stays |
|---|---|
| `trust_status` | Guardrail-internals vocabulary (OB2-T8). The value set will churn as detectors change; publishing it freezes a taxonomy that is not ready to be frozen. |
| `trace_id` | An OTel id (OB2-T14) meaningful only to whoever runs the collector. A tenant holding an API key has nothing to do with it. |
| `error_details` | Gated on `TAMTREE_SHOW_ERROR_DETAILS` (D-E8) — a deployment-local debugging affordance, and a traceback is not a contract. The public error path stays the §11.1 envelope plus the §6.14 taxonomy on `run_failed`. |
| `flow_name`, `step_count` | Denormalized conveniences for one list view. An app has `flow_id` and the steps endpoint. |

**Consequence for the three comments:** they are rewritten to cite this ADR — stating that
these fields are studio-only *on their own merits*, not because `/v1` cannot grow. A reason
that is true survives; a reason that is a proxy for something else misleads the next reader.

## Consequences

- Batch A widens `RunOut` and adds four routes. The snapshot diff must be read by hand, every
  time, and must contain no removal, rename, narrowing, or newly-required field. That is
  invariant 1 of the subproject's plan.
- Generated clients regenerate in the **same** change (`make clients` + `make clients-check`),
  per the stated two-step rule, or the determinism gate goes red on someone else's branch.
- A client written against the old `RunOut` keeps parsing unchanged — every added field is
  optional and defaulted. This is the property that makes the decision safe, and any future
  addition that cannot claim it is out of scope for this rule.
- The bar for *what* gets added stays high. Append-only is permission to grow the contract, not
  permission to stop thinking about what belongs on it. The table above is the worked example
  of the judgement, not a one-off exemption.

## Notes

- Tokens and cost read **zero until the run is terminal** — the rollup is written on the
  terminal transition. Documented in the API contract (`docs/extend/api.md`) rather than hidden; a partial number
  presented as a total is worse than a zero.
- This ADR governs `/v1` only. `/api` remains the studio's surface, versioned with the app,
  free to change, and explicitly not to be scraped (`docs/extend/api.md:116 @ dd0c3634`).
