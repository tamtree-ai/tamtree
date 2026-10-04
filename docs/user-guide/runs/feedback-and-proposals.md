# Insights, feedback and change proposals

*For: Builders · Assumes: flows that have actually run.*

## What it is

Three surfaces that together form one loop: **see what happened**, **capture
what a real person thought of it**, and **turn a bad answer into a change that
has to pass the gate**.

```
insights  →  what is this workspace doing, and what is it costing?
feedback  →  a rating on a finished run, from the person who received it
proposals →  "this step went wrong; the instructions should say X"
```

They are worth understanding together because the loop is the point: negative
feedback becomes an eval case automatically, and an eval case is what stops the
same regression shipping again.

## Insights

```
GET /api/insights/summary
```

A single read-only rollup — spend, quality and activity — over runs, the usage
ledger, quality rollups and flows. It is what the dashboard renders.

One scope decision worth knowing: **eval and test runs count as executions
here**. The summary answers "everything that ran", not "production only". If you
are billing or reporting on production volume, filter runs yourself rather than
reading this number.

## Feedback

Two surfaces over one table, with deliberately different audiences:

| Endpoint | Who calls it | For |
|---|---|---|
| `POST /v1/runs/{id}/feedback` | your application, with an API key | recording a rating + comment on a finished run |
| `GET /api/feedback` | the studio session | listing feedback for the dashboard |

The `/v1` one is the one you integrate with — a thumbs up/down at the end of a
conversation, a star rating on a generated document.

**Negative feedback seeds an eval case.** A rating of 2 or below auto-creates a
case in a per-workspace "User feedback" suite, from the run's trigger payload.
That is the loop closing: real dissatisfaction becomes a regression test the
promotion gate can block on. Seeding is best-effort and deduped one per run, and
the feedback row is always recorded even when there is no payload to seed from —
so you never lose the signal because the automation could not act on it.

The end user is resolved from the run's conversation at write time, so a later
erase catches feedback left outside the conversation chain. See
[End users and privacy](../../developer-guide/embed/end-users-and-privacy.md).

## Change proposals

```
POST   /api/change-proposals              raise one from a run step
GET    /api/change-proposals[/{id}]       list, read
POST   /api/change-proposals/{id}/apply   write it into the draft
POST   /api/change-proposals/{id}/dismiss
```

A proposal is trace-to-fix: you are looking at a step that went wrong, and you
want to say *the instructions should have said this instead*. It targets a
string parameter on a node — an LLM step's system prompt, a crew member's
instructions, or the crew lead itself — and it targets the flow's **draft**.

Creation snapshots the target's current draft value, which is what lets the UI
show before/after and lets apply notice that the draft has moved underneath it
since the proposal was raised.

**Apply rewrites the draft and nothing else.** It never creates or activates a
version. The edit reaches production only through the normal publish path and
its promotion gate — a proposal is a suggestion with a diff attached, never a
back door around evals.

## Gotchas

- **Agent-managed lead instructions cannot be machine-applied.** Applying returns
  `409`. Edits to a standalone Agent take effect immediately, which would bypass
  the gate entirely — so a human applies those on the agent page and dismisses
  the proposal. This is the one place the loop deliberately stops short of
  automating itself.
- **A proposal can go stale.** If someone else edits the draft after the snapshot
  was taken, apply can tell — read the before/after rather than applying blind.
- **Feedback needs a *finished* run.** There is nothing to rate until it is done.
- **The auto-seeded suite still has to be attached.** Cases land in a "User
  feedback" suite; that suite gates publishing only once it is attached to the
  flow with a threshold. Seeding creates the evidence, not the gate.
- **Insights is a rollup, not an audit trail.** For "who changed what", read the
  audit surface in [Workspaces and access](../workspace/members-and-access.md).

## See also

- **[Watching your workflows run](watching-runs.md)** — the per-run view these
  aggregate.
- **[Workspaces and access](../workspace/members-and-access.md)** — the roles that gate
  each of these surfaces.
- **[API reference](../../developer-guide/connect/api.md)** — auth for the `/v1` feedback endpoint.
