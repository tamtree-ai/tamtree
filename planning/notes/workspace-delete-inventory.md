# Workspace-delete cascade & cleanup inventory (WM9, CP-W3 gate)

**Status:** groundwork for `DELETE /api/workspaces` (phase-3 task 5). This
document is the ⛔ CP-W3 artifact — no deletion code exists yet. It pins what a
`DELETE FROM workspaces WHERE id = :ws` does and does *not* clean up, so the
task-5 ordering can be reviewed before a line of deletion code is written.

Evidence was taken by introspecting the **migrated schema at head** (0043) in a
throwaway probe (`pg_constraint` for every FK + its `confdeltype`,
`information_schema` for every `workspace_id` column), not read off migrations
by eye. Non-DB seams cite the owning module.

---

## 1. FK graph — does the DB cascade reach everything?

**Result: yes, cleanly. Nothing orphans, nothing blocks.** Every one of the
**60 tenant tables** that carries a `workspace_id` has a direct
`REFERENCES workspaces(id) ON DELETE CASCADE`. There is **no `RESTRICT` and no
`NO ACTION`** anywhere in the FK graph pointing at `workspaces`, so the single
`DELETE FROM workspaces` statement removes every tenant row in one shot.

The one non-`CASCADE` edge into `workspaces` is the pointer this workstream
added:

| Child | Column | ON DELETE | Why it's correct |
|---|---|---|---|
| `users` | `last_workspace_id` (0043) | **SET NULL** | Deleting a workspace must not delete the *users* who were members — it nulls their landing pointer instead. Load-bearing: without it the delete would either block or strand a dangling pointer. |

Tenant tables confirmed to cascade (all `ON DELETE CASCADE` → `workspaces`),
including every partition:

```
agent_guardrails, agent_knowledge, agent_memories, agents, agent_skills,
agent_tools, agent_versions, api_keys, audit_log, budgets, change_proposals,
conversations, credentials, end_user_identities, end_users, eval_cases,
eval_runs, eval_suites, feedback, flows, flow_tags, flow_versions, folders,
guardrails, guardrail_events(+_202607/_202608), idempotency_keys, kb_chunks,
kb_documents, knowledge_bases, mcp_servers, model_profiles,
online_eval_samples(+_202607/_202608), personas, persona_versions, policies,
policy_versions, projects, promotion_gates, quality_rollups, routing_rules,
runs, run_steps(+_202607/_202608), skills, skill_versions, tags, tools,
triggers, trigger_state, usage_ledger(+_202607/_202608), webhooks, widgets,
workspace_invites, workspace_keys, workspace_memberships, workspace_plugins
```

Intra-workspace FKs with `SET NULL`/`CASCADE` between tenant tables (e.g.
`runs.conversation_id → conversations SET NULL`, `flows.folder_id → folders SET
NULL`, `flow_tags → flows/tags CASCADE`, `agents ⇄ agent_versions`) are all
inside the same workspace and are removed anyway when `workspaces` cascades.
`model_pricing` is global reference data (no `workspace_id`) — untouched, by
design.

**Non-tenant FKs that reference `users` (not `workspaces`)** —
`flow_versions.published_by`, `credentials.*`, `workspace_invites.created_by` —
are all `SET NULL` and are irrelevant here: those rows cascade away via their
own `workspaces` FK before the `users` edge matters.

> **Conclusion for task 5:** a single `DELETE FROM workspaces WHERE id = :ws`
> under the workspace's own context is sufficient at the DB layer. No
> table needs pre-deletion, no `RESTRICT` needs working around. The risk is
> **entirely outside Postgres** — the three seams below.

---

## 2. Temporal artifacts (schedules + in-flight runs)

The DB cascade deletes `triggers`, `webhooks`, and `runs` rows, but **Temporal
objects live in a separate system and are not touched by a DB delete.**

**(a) Trigger Schedules — must be deregistered before the row delete.** Active
schedule/polling triggers own a Temporal Schedule whose id is stored in
`triggers.temporal_schedule_id` (naming `tamtree-trigger-{id}`,
`triggers.py:8`). The existing seam is
`deregister_flow_triggers(conn, *, workspace_id, flow_id, temporal)`
(`triggers.py:55`) — it **deletes the Temporal Schedule first, then the DB
rows** (`RPCError` on an already-gone schedule is suppressed). Ordering is
inverted from the normal DB-before-Temporal rule precisely because the schedule
id comes from the row about to be deleted. **Task 5 must call this for every
flow in the workspace *before* the `DELETE FROM workspaces` cascade**, else the
schedules are orphaned and keep firing against a workspace that no longer
exists. (A fire from an orphaned schedule already fails closed — the trigger row
is gone — but leaving live schedules is unacceptable.)

**(b) In-flight runs — the live-run refusal + advisory lock.** A running crew
is a Temporal workflow `run-{run_id}` in `settings.temporal_namespace_runs`
(`mcp_server.py:291`). A DB delete would leave it executing against deleted
rows. Task 5 refuses while any run is live: under the **P9.7 per-workspace
advisory lock** `pg_advisory_xact_lock(hashtext('runq:{ws}'))`
(`concurrency.py:58-59` — the *same* key the admission path takes), count
`runs WHERE status IN ('queued','running')`; `> 0` → **409**. Because delete and
admission serialize on that lock, the check-then-delete window cannot admit a
new run: a concurrent admission either runs before the delete (counted → 409) or
blocks until the delete commits (then fails — its workspace is gone). This
closes the residual race the plan flags. Runs that are *already* live at delete
time are the reason for the refusal — we do not terminate them from under the
user; the owner stops them first.

---

## 3. Object store & conversation-thread checkpoints

**(a) Object store — one clean prefix delete.** Run payload blobs (trigger
items, node inputs/outputs at `runs.input_ref`/`StepResult.output_ref`) are keyed
under a per-workspace prefix: `ws/{workspace_id}/...` (`stores.py:117`). The
`ObjectStore` protocol has `delete_prefix(prefix)` (`stores.py:130`). **Task 5
does a best-effort `deps.object_store.delete_prefix(f"ws/{workspace_id}/")`**
after the DB delete; a failure is **logged, not raised** (the workspace is
already gone from the DB — a leaked blob is a retention-sweep problem, not a
correctness one). If `object_store` is unavailable, log and move on.

**(b) Conversation-thread checkpoints — orphaned-until-erased, needs pre-collection.**
LangGraph checkpoint/thread state lives in the ai-worker's `threads` schema,
reachable **only from the ai-worker** (§10.3), keyed by
`TenantCheckpointer.thread_key` (derived from workspace + conversation id,
`models.py:283`). The only erase seam is
`SegmentRunner.erase_threads(workspace_id, conversation_ids)` (`stores.py:367`),
dispatched through `PrivacyEraseWorkflow` — it is **per-conversation and needs
the conversation ids**. But `conversations` rows **cascade away** with the
workspace, so the ids are gone after the delete.

> **Decision needed at CP-W3 review:** either (i) **collect
> `conversation_ids` for the workspace *before* the cascade** and dispatch
> `erase_threads` (thorough — matches the GDPR-erase seam), or (ii) explicitly
> accept **"thread checkpoints orphaned until the retention sweep"** and record
> that user-visible implication. Recommendation: **(i)** for parity with the
> P6.8 erase guarantee — collect ids in the same transaction that reads the run
> count, dispatch the workflow best-effort after the DB delete. Flagging for the
> reviewer to pin.

---

## 4. Audit destination — the delete row must outlive the workspace

`workspace.delete` **cannot** be a normal tenant audit row: the workspace's own
`audit_log` rows cascade away with it, so a tenant-scoped row would delete
itself. It must be an **instance-level** row (`workspace_id IS NULL`), which the
0036 `instance_events` INSERT policy exists to allow
(`WITH CHECK (workspace_id IS NULL)`; policies are OR'd, so a NULL insert passes
regardless of `app.workspace_id`, and the 0024 tenant read policy hides NULL
rows from every `GET /api/audit`). Task 5 writes it via `record_audit` with a
context whose `workspace_id` is `None`, **metadata carrying the identifying
detail that is about to vanish**: workspace id, name, slug, actor user id, and
member count. Write it **before** the `DELETE FROM workspaces` (the actor is
still a member) but it persists after (NULL scope, no cascade).

---

## Proposed task-5 ordering (for CP-W3 review to confirm/adjust)

1. Gate: `require_role(ctx, "owner")` (matrix `_ADMIN` + in-handler owner) and
   `confirm_name` must equal the workspace name exactly (else 422).
2. Take `pg_advisory_xact_lock(hashtext('runq:{ws}'))`; count live runs →
   `> 0` → **409** (no writes).
3. Collect `conversation_ids` (for §3b) and workspace name/slug/member-count
   (for §4) while the rows still exist.
4. `deregister_flow_triggers` for every flow in the workspace (Temporal
   Schedules gone — §2a).
5. `token_version += 1` for **all** members (SEC-A3 — every session dies).
6. Instance-level `workspace.delete` audit (`workspace_id IS NULL` — §4).
7. `DELETE FROM workspaces WHERE id = :ws` — the cascade (§1).
8. Best-effort, failures logged not raised: `object_store.delete_prefix(
   f"ws/{ws}/")` (§3a) and `erase_threads(ws, conversation_ids)` (§3b).
9. Response: leave-endpoint landing semantics for the acting owner (land in
   their next workspace, or clear the cookie).

**Open question for the reviewer:** §3b — collect-and-erase (recommended) vs.
orphan-until-retention. Everything else above is determined by the evidence.
