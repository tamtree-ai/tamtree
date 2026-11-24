# ADR 0025 — A crew runs one model call per activity; the workflow runs its tools and members

**Status** Accepted · **Decided** 2026-11-08 · **Accepted** 2026-11-09 (merged to `main` as `a2ddd983`)

*Planned in the `2026-11-05-crew-chat-answer-delivery` planning subproject, Phase H (local labels O7–O18, R1, R2,
S0–S5). Citations are pinned to `a2ddd983`, the merge commit. One question is still open at acceptance: O16, how
the workflow's in-process branch is retired (see "Open after acceptance").*
---

## Context

A crew turn runs in one box: the `run_crew_segment` activity. It holds up to `segment_max_turns` lead turns
(default 10, `packages/engine/tamtree_engine/models.py:590 @ a2ddd983`), every tool call, and every member the lead
delegates to, for up to 30 minutes on a `tq-crew` slot (§6.5). When anything in the box fails, the box is retried:

- **One failing task cancels its running siblings.** `create_agent` sends each tool call as its own LangGraph task.
  When one raises, LangGraph cancels the others still running in that superstep
  (`langgraph/pregel/_runner.py:621`, langgraph 1.2.8).
- **Finished siblings are kept.** LangGraph saves each finished task's writes (`put_writes`), so a retry reruns only
  unfinished tasks. This is the §6.4 per-superstep resume, and it stays.
- **A member that was mid-run resumes; it does not restart (S0, settled).** The member graph inherits the lead's
  checkpointer, and its checkpoint namespace is the same across attempts. A member whose second call failed (by
  raising, or by the segment being cancelled mid-call) made 3 calls in all, not 4, and its tool ran once under one
  idempotency key. This held on Postgres with a fresh runner per attempt, the way a retry lands on a new worker.
  So **lost member work is not step mode's case.** Its case is sibling cancellation, the box's length, and growth.
- **Measured (S0): one failure cancels the still-running siblings, and they rerun from their start.** Of four
  parallel members, the one that had finished was kept and not rerun. The one that raised and the two still
  running (cancelled) ran again. The lead's delegating call was not repeated.
- **Nobody can rerun the failed work.** When the segment's attempts are spent, the turn fails, and the only way on
  is a new message. Pipelines have "Resume from here" (§6.2.1). Crews have nothing like it.

**What this does not fix.** A 5-minute model call is still a 5-minute step. The evidence run's loss (one member
call past the 300 s stall) would be the same under step mode. That case is covered by streaming progress and the
per-call idle timeout (`CREW_CALL_IDLE_S` = 120 s, `CREW_CALL_DEADLINE_S` = 600 s, answer delivery B1 and G2).
Step mode is justified by parallel members, multi-call members, and growth, not by the evidence run.

## Decision

**Step mode: one model call per step activity. The workflow runs everything else, and each member is a child
workflow on its own thread. State stays in Tamtree's checkpointer.** (O7)

```
CrewWorkflow (one per conversation)
 loop:
   step activity: load thread → one model call + middleware → save thread → return tool calls
   for each tool call, in parallel:
       runtime tool          → run_tool activity (tq-tool)
       task (delegation)     → CrewMemberWorkflow child: the same loop, on the member's own thread
       code_run/run_pipeline → as today
       request_human_input   → as today (park, then signal)
   resume the thread with all results → next step
 until final_answer
```

- **The harness and its middleware stay inside the step activity.** Guardrails, summarisation, reflection cadence,
  structured answer, member events and usage run as today. None of them becomes deterministic workflow code.
- **The thread stays in the `TenantCheckpointer`** (`packages/ai/tamtree_ai/checkpointer.py:72 @ a2ddd983`,
  `threads` schema, §19.4), keyed by the conversation (`packages/engine/tamtree_engine/workflows.py:2520 @ a2ddd983`).
  The workflow carries refs and tool calls, never messages.
- **Every tool and `task` uses the existing pause-and-resume path:** `interrupt()` in the tool, the work in the
  workflow, `Command(resume=…)` back (`packages/ai/tamtree_ai/code_run.py:62 @ a2ddd983`,
  `packages/ai/tamtree_ai/harness.py:2518 @ a2ddd983`).
- **The lead's tool names and schemas are unchanged** (`task`, `think_tool`, `write_todos`, `final_answer`).

### Rerunning failed work, at three levels

1. **Automatic.** Temporal retries only the failed step or tool. Siblings keep running, and results in history are
   kept.
2. **By the lead (R2).** When a member's or tool's retries are spent, its call gets an error result ("Financial
   Modeler failed: <the §6.14 sentence>. No result came back."), not a failed run. Only the lead's own step failing
   fails the turn.
3. **By the person (R1).** A failed turn shows **Retry from where it failed**: a new run on the same thread that
   resumes the last checkpoint, with lineage in `replay_of_run_id` and `replay_step`. Turn-level only (O12).

R1 and R2 were built on the in-process path first and merged on their own, ahead of step mode (O11, merge
`8c6ca78e`). Both carry over to step mode. R1 in step mode re-runs a member that had already finished when the turn
failed, because the retry is a new run and a member's thread is keyed by its run (O17, accepted for now).

### Limits, each with its number

| # | Limit | Value |
|---|---|---|
| L1 | Payload inline in history | ≤ 32 KB; larger tool results and member replies go to the object store as a ref (Temporal refuses > 2 MB) |
| L2 | History roll-over | `continue_as_new` when `is_continue_as_new_suggested()` or at today's turn count, **only between steps with nothing pending** |
| L3 | Parallel members per turn | `max_parallel_members` on `CrewSpec`, default = the workspace's MS4 heavy cap. Extra ones wait in the workflow, not on the queue. One semaphore per lead step, which is the whole tree at depth 1 (L4) |
| L4 | Delegation depth | **1, per §5.1 (CW10). Decided 2026-11-08: S4c's recursive delegation is not done.** Only the lead delegates, and it waits while its members run. A member's own step has no `task` tool (pinned by `test_a_member_cannot_delegate_in_its_own_step`), and `CrewMemberWorkflow` refuses any `delegate`. Recursion would need a §5.1 change and a new authoring surface; reopen it only for a product need |
| L5 | LiteLLM retries inside a step | 0. Temporal's retry policy owns retries |
| L6 | Child workflow id | `<run workflow id>:m:<call_id>`, `ParentClosePolicy.REQUEST_CANCEL` |
| L7 | Usage row key | the step activity id, so a retried step records spend once |
| L8 | Cost-cap overshoot | **Built 2026-11-08 (S4d).** One call's estimation error: each step **reserves** its estimate (prompt tokens × price + max-output allowance) in one atomic Postgres update, and settles after. Without reservations it would be one call per running agent |
| L9 | Live thread size | bounded by summarisation at `context_budgeter.threshold_tokens` (`packages/ai/tamtree_ai/harness.py:2034 @ a2ddd983`). S0: a one-call segment writes 5 checkpoints and **21 KB at 1×, 55 KB at 3×, 171 KB at 10×** the evidence thread. That's linear in the thread, so the store grows quadratically without L10. Summarisation capped the live thread at about 172 messages in S0 (the fake tokenizer, default trigger). The hosted model's real cap is checked in S5 |
| L10 | Checkpoints kept per thread | **Built 2026-11-09 (H-5b, `ddc338a3`): the last 10 per namespace (`CHECKPOINTS_KEPT`), pruned inline after each successful step, with the blobs no kept checkpoint points at.** Only the latest is ever read (resume, and R1, which resumes the failed turn from it). **Deviation:** inline, not on a schedule. The threads schema is reachable only from the AI worker, so a schedule would need new namespace plumbing. Inline, a thread is pruned whenever it is used |
| L11 | Step overhead (O8) | ≤ 1 s at p95, and ≤ 10 % of the median lead call. **S0: about 0.12 s at p50 and 0.25 s at p95 at 10×**: a Temporal activity round trip of about 100 ms (flat from a 64 B ref to an inline 256 KB), plus load, build and save, which is 19 ms p50 / 20 ms p95 at 1× and 64 ms p50 / 151 ms p95 at 10× on Postgres (10 / 27 ms of that is building the agent and middleware). **Go** |
| L12 | Event order | `seq` assigned once per run, not by each publisher (today `seq=0` at publish, `packages/ai/tamtree_ai/events.py:530 @ a2ddd983`) |

### Queues, fairness and providers

- **Queues (O13).** Steps on `tq-crew`, `run_tool` on its own `tq-tool` from S3 on, same names on every deployment.
  Each queue's workers scale on their own backlog, so a slow plugin tool never blocks a lead's model call.
- **Fairness.** Activities set Temporal's `fairness_key` to the workspace id, and `priority_key` puts interactive
  chat turns ahead of scheduled crews. A production Temporal server's support is checked in S3.
- **Provider rate limits (O15, built 2026-11-09, `ddc338a3`).** `provider_rate_buckets` (migration
  `1793500000`): one global row per provider key, named by a hash of the provider and key, with no secret and no
  workspace. A 429 parks the key for every worker for its `Retry-After`. `TAMTREE_CREW_PROVIDER_RPM` adds an
  optional token bucket. Each step-mode call asks first (`TamtreeChatModel`, per profile, so a cascade's
  fallbacks count too). A wait over 10 s fails the step as a retryable error with `retry_after_s`, and the
  activity boundary makes that Temporal's `next_retry_delay`. A broken store fails open. Redis only if the S5
  load test shows contention.
- **Tool retry class (O14).** `ToolSpec.retry: "idempotent" | "side_effect"`. A `side_effect` tool gets one
  attempt unless its runtime honours the idempotency key. Third-party tools default to `side_effect`. This is a
  plugin-SDK contract change with a `CONTRACTS_VERSION` bump, and it lands with S3.

### The switch, upgrades and the exit

- **No switch (O9, decided 2026-11-09).** Every new crew run sets `step_mode`. A run keeps the path it started
  on: `CrewRunInput.step_mode` defaults to False, so a run from before the field existed stays in process.
- **Upgrades.** Temporal Worker Versioning: runs pin to the build they started on, and `continue_as_new` moves
  them to the current one. `workflow.patched` is the fallback.
- **One path, now (O9, 2026-11-09).** The in-process path is removed on this branch, before the merge, not 4
  weeks after a production default. Rollback is redeploying the previous image. The workflow's in-process branch can
  go only once no run replays through it (O16: drain first, or pin with Worker Versioning).
- **The merge is gated by a load test (S5):** a scripted FakeModel run of 50 crews at once, each with
  4 members and 3 tools per step, across 5 workspaces. It must show bounded queue wait, no workspace starved,
  and checkpoint growth inside L9 and L10.

### Tools as activities (S3, landed 2026-11-08)

- **Queue:** `run_tool` runs on **`tq-tool`** (O13), with `Priority(fairness_key=<workspace>)`.
- **Retry class:** `ToolSpec.retry` (O14, contracts 2.13.0). An `idempotent` tool retries 5× with backoff,
  and a `side_effect` tool gets one attempt.
- **Timeout:** the tool's `timeout_s` + 30 s, with a 30 s heartbeat timeout. A background task beats every 10 s.
- **Payload:** a result over 32 KB is an object-store ref.
- **Ordering:** event `seq` is already stamped per run by the event store (`publish_stamped`, Redis `INCR`), so
  parallel tools need no new ordering.
- **Switch:** `CrewRunInput.step_mode`, set True by every crew-run start (O9, 2026-11-09: no switch).

### State between steps (the S2 audit, 2026-11-08)

Each step is a fresh activity, so nothing may live in memory from one step to the next. Every mutable field of the
harness, the emitter and each middleware was read. The test runs a scripted crew as 1-turn segments and as one
10-turn segment, and the two must match on tool calls, trace rows, events, spend and answer
(`test_a_crew_split_into_one_turn_segments_runs_as_one_segment_does`).

**Three were wrong on today's path too, and are fixed in S2.** `start_turns` moves only on Continue-As-New, so
every segment in between restarted from it:

| State | Was | Now |
|---|---|---|
| `_TurnClock` (§17.6 key `run:turn:call`) | restarted per segment. With a provider that numbers call ids per reply, a later call **was skipped as a retry of an earlier one** | starts at `segment_seq`, the run's turn count |
| Delegation step ids | `delegate:{segment-local index}:{member}`, reused by the next segment. `run_steps` keeps one row per id, so **later hand-offs overwrote earlier trace rows** | `delegate:{run turn}:{member}`, `-2`… for a repeat in one turn |
| Event `iteration` | restarted per segment. The server pairs an act with its observe by it | the emitter's `iteration_base` adds the run's turn. `model_calls` stays per segment |

**Already passed in, or saved:** usage totals (C1 `usage_base`, read by the activity), the cost budget (the
activity reads the spend), the scratch filesystem (saved every superstep), `binary_sink` (the workflow
accumulates refs), the simulate recorder (persisted per segment), and the `code_run` cap (workflow state).
`_streamed_this_turn` and the progress ticker live inside one call or one activity, so they're fine.

**Fine today, carried by S4** (a delegation runs inside one superstep until members become child workflows):

- The CE2 per-delegation event cap (`_member_events`, `_member_hidden`): it becomes the member child
  workflow's own count, carried in its state. Counting persisted events would cost a read per event.
- `_member_by_call` (call id → member): derive it from the lead's `task` call in the thread.
- `UntrustedLedger.delegations`: the member child returns `read_untrusted` with its result, and the lead's step
  sets the `untrusted_read` private state, which is already checkpointed.

The other middlewares (guardrail, tool arguments, reflection, structured answer, tool failures, member usage,
member events, interrupted calls) hold config only.

**Rollout note:** a segment retried across the deploy computes a different §17.6 key from its first attempt.
A tool call in flight at that moment can run twice, once per key.

### Members as child workflows (S4b, 2026-11-08)

- **The lead's `task` parks.** It keeps its name, schema and description, and interrupts as
  `{kind: "delegate", member, brief, call_id}`. It resumes with `{ok, reply | reply_ref | error, read_untrusted}`.
  `read_untrusted` sets the lead's checkpointed `untrusted_read`, as planned under S2.
- **One `CrewMemberWorkflow` per delegation.** It steps through the existing `run_crew_segment` with
  `member` set; no separate activity type. That reuses the cost-cap read, `usage_base`, the heavy limiter and
  usage recording. Its tools park and run as `run_tool` activities, as the lead's do.
- **A delegation is keyed by (lead turn, call id),** not the call id alone: some providers number call ids per
  reply (the S2 finding). Child id `<run wf id>:m:<turn>:<call id>`. Tool keys and usage rows carry
  `m:<turn>:<call id>:`.
- **The member's thread is `<conversation>/m/<run>/<turn>/<call id>`.** It sits under the conversation's
  thread, so `erase_conversation` erases it by prefix (§10.3 GDPR path).
- **Bound:** `max_parallel_members` on `CrewSpec`, set by `load_crew` from the workspace heavy cap (L3). It
  is a workflow semaphore per step; counting across the tree is S4c.
- **R2:** a child that failed for good with a `transient`/`platform` cause is an error result for the lead.
  A `workflow`/`resource` fault fails the turn. A member's budget or cost stop ends the run.
- **A reply over 32 KB** goes to `member_reply_key` and travels as `reply_ref`.
- **Parity difference:** the CE2 "N more steps hidden" note comes from the member's own last step, not
  from the lead's `task` result.
- **A member's human wait (S4b-3).** The child ends with `awaiting`, and the run asks in the conversation
  through the lead's own wait, one question at a time (one inbox). The member's next child generation
  (`<child id>:<n>`) resumes its thread with the reply. No parent↔child signals: the child never waits.

### Measured at the merge (S5)

- **Parity.** Five scripted crews recorded on the in-process path (at `1dc5792b`, the last commit that had it)
  match the step path on answer, turns, steps, billed usage per agent, events, tool calls, and the exact messages
  every model call was shown (`packages/ai/tests/test_crew_parity.py @ a2ddd983`; the normalised differences are
  named in its docstring).
- **Load.** 50 crews at once, 5 workspaces, 4 members, 3 tools per member step, on real Temporal and Postgres with
  `PgProviderLimiter` at 300 rpm on one key, finished in 40.4 s at the default heavy cap. Queue wait p95 was 0.000 s
  on `tq-crew` and 0.059 s on `tq-tool`, and workspace medians were 25.6–37.7 s, so none was starved. At most 8
  checkpoints were kept per thread, inside L10 (`packages/server/tests/test_crew_load.py @ a2ddd983`).
- **The load test changed two things.** A step-mode `run_crew_segment` is not held to MS4's per-worker heavy cap,
  and both step call sites set `Priority(fairness_key=<workspace>)` (O18); with the cap applied to steps, the test
  failed. And a step retried after its resume went in no longer adds an empty user message, which made every
  affected crew start its turn over.

## Why not the alternatives

- **One activity per member, members still in-process inside it.** Each member is still one long box with its own
  watchdog and checkpoint store, and can't wait for approval.
- **Temporal's LangGraph plugin** (`temporalio.contrib.langgraph`, Public Preview since 2026-07-16). Its API is
  experimental, it doesn't document `create_agent`, middleware or deepagents, and it keeps state in Temporal history
  with an in-memory checkpointer. That conflicts with the conversation thread and the §19.4 `threads` schema.
  Worth re-checking once it leaves preview.
- **A hand-written agent loop in workflow code.** Fully Temporal-native, but every middleware that does I/O would
  have to become an activity. It amounts to rewriting the harness.

## Consequences

- **Many short activities instead of one long one.** More Temporal history, scheduling and checkpoint writes per
  turn. L1, L2, L9–L11 bound them, and S0 and S5 measure them.
- **One crew path in the harness.** The in-process stream loop, its stall watchdog, in-process members and
  LiteLLM's own retries are gone. The workflow keeps its in-process branch only so that runs started before the
  deploy can replay (O16).
- **Contracts.** New segment kinds in the executor protocol, the `ToolSpec.retry` field (`CONTRACTS_VERSION`
  bump), and an R1 `/v1` route (OpenAPI and generated clients).
- **Member threads are tenant threads.** `<conversation>/m/<run>/<turn>/<call id>` lives under the checkpointer's workspace key
  (§10.3), and the §10.4 retention purge removes them with their conversation.

## Open after acceptance

- **O16: retiring the workflow's in-process branch.** It goes once no open run on a deployment has `step_mode`
  unset. Recommended: drain first, since a small deployment has few open runs; Worker Versioning
  (above) is the long-term answer once a production Temporal's support is checked. Removing the branch is a code
  change, not a change to this decision.
- **Production evidence.** Every number above is local. A run on a production deployment against the success
  criteria follows the deploy.

## How it was decided

- **S0 is done (2026-11-08)**, on throwaway branch `spike/crew-step-s0` (`9a862285`). Its numbers are in L9 and
  L11, and both facts are in Context. The verdict is **go** on the recommended O8 threshold. The worst step
  (0.25 s at p95 at 10×) is under 1 s, and the p50 of about 0.12 s is under 10 % of the evidence run's 5–20 s
  lead calls.
- **Caveats on S0.** Postgres was a local container, so a production network adds latency per round trip. The
  dev Temporal's round trip was a flat 100 ms, which looks like a fixed scheduling delay. Worth checking
  eager activity execution in S4.
- **O8 is confirmed (2026-11-08).** O10, O13 and O14 were confirmed 2026-11-08, and O15 (Postgres) on 2026-11-09.
  **O9 was decided against the recommendation on 2026-11-09:** no switch, and no 4-week exit. Step mode is the
  only path for new runs.
