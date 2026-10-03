# ADR 0005 — A step waits for an outside event by suspending in the workflow, not in an activity

**Status** Accepted · **Decided** 2026-09-28 · **Accepted** 2026-10-03 (merged to `main` as `e5b0e802`)

*Planned in the `2026-09-28-cloud-functions` planning subproject, amended during its F2 build
(2026-09-30). Code citations are pinned to `e5b0e802`, the merge that shipped it.*

---

## Context

A step sometimes has to wait for something outside Tamtree to happen: a long job running in the
user's cloud function, a Durable Function that answers `202` with a status URL, or a person or
system that will call a URL. Three features need this:

- the Cloud Function node's `callback` mode;
- its `polling` mode;
- the Wait node's "until a webhook is called" mode.

An earlier plan chose **Temporal async activity completion**: the activity stores its task token,
calls `activity.raise_complete_async()`, and a route later completes it. It argued the step would
stay an ordinary activity, with "retries, timeouts and heartbeats" intact and no workflow change.
The code contradicts this:

1. **Heartbeats.** Every node step is scheduled with a heartbeat timeout
   (`packages/engine/tamtree_engine/workflows.py:1078 @ e5b0e802`), and that timeout is the
   worker-crash detector (`packages/engine/tamtree_engine/activities/pipeline.py:246 @ e5b0e802`).
   After the handoff nothing heartbeats, so every wait dies at 30 s. The only fix is to turn the
   heartbeat off for those steps, and then a worker crash *during the invoke* leaves the step
   hanging until its maximum wait, which could be hours or days.
2. **Retries.** A timeout-driven Temporal retry re-runs the activity, which re-invokes the user's
   function. That is a second bill and a second side effect, and nothing in the run shows it as a
   deliberate retry.
3. **The Wait node is not an activity.** A timed Wait is a durable `workflow.sleep` in the workflow
   (`packages/engine/tamtree_engine/workflows.py:805 @ e5b0e802`). Waiting for a webhook there
   needs a workflow signal whatever is chosen for functions, so async completion would give the
   resume route two back-ends.
4. **The workflow changes either way**, for the per-step timeout and heartbeat overrides. The "no
   workflow change" benefit did not exist.

## Decision

A step waits for an outside event by **suspending**:

- The node's activity does the short part (prepare a single-use resume token, invoke) and returns
  `StepResult(status="suspended")`. It is heartbeated and crash-detected like any other step.
- The **workflow** does the waiting:
    - a durable `wait_condition` for a `resume_step` signal, bounded by the deadline, for callbacks;
    - a loop of durable timers and short poll activities, for polling.
- The public route `POST /webhook/resume/{token}` stores the body and signals the workflow. A
  normal `finish_node` activity then turns the stored body into items, through the node's optional
  `resume()` method.
- The capability is **generic**. `ExecutionContext.prepare_resume()` / `suspend()` and the optional
  node methods `resume()` / `poll()` are part of the plugin contract (`CONTRACTS_VERSION 2.1.0`,
  additive), so any node can wait for a callback. The Wait node's webhook mode uses the same
  machinery, and needs no node method.

The full contract is in the planning subproject's `02-spec.md` §5.

## Consequences

**Better:**

- No step holds an activity while it waits, so no worker slot and no heartbeat are needed, and the
  wait costs zero compute however long it is.
- Worker-crash detection keeps working for the part of the step that does work.
- A retry after a reported failure is an explicit workflow decision: visible in history, counted in
  `run.attempt`, and given a fresh token.
- One mechanism serves functions, Wait-webhook, and any third-party node, such as an e-signature
  connector or an async video-generation job.

**Costs:**

- A new `StepResult` status and a signal handler in `PipelineWorkflow`.
- A `resume_tokens` table.
- A contract bump (additive).
- The golden-history replay suite must pass unchanged. No `workflow.patched` marker is needed,
  because no existing history contains the new status or mode.
- Polling adds history events, bounded to about 1,000 ticks per step by the interval rule.

**Not changed:**

- The run lifecycle has no new run status. A `step_waiting` event carries the state instead.
- `/v1` gains nothing ([ADR 0001](0001-v1-append-only.md) is untouched).
- Run callbacks keep `X-Tamtree-Signature`.

## As built

The build followed the decision as stated. These points were settled during it and belong with
it; the full deviation tables are in the planning subproject's `02-spec.md` §10.

- **A retry after a resumed half fails.** When `finish_node` (`resume`) or `poll_node` reports a
  failure and the node has retries left, the **workflow** dispatches the step again as attempt
  *n + 1*, after the node's backoff, with a fresh token. `NodeStepInput.attempt_base` carries the
  attempt number across the new dispatch, because Temporal's counter restarts at 1. Configuration
  faults and `workflow.wait_timeout` are not retried. `finish_node` itself is non-retryable:
  `resume` reads a stored body and fails the same way every time.
- **The worker may create a workspace's first DEK.** A Wait node's token is kept sealed under the
  workspace DEK, because `$execution.resume_url` shows the same URL to the step that sends it and
  to the Wait that waits on it. Sealing may have to mint the workspace's first DEK. Migration
  `1790570000` grants `INSERT ON workspace_keys` to `tamtree_engine`. The worker already holds the
  root key and reads every DEK, so this grants no new read. No other token is stored recoverably.
- **A webhook Wait takes the ordinary step path**, not the timer branch, so `on_error`, step rows
  and step events apply to it as to any step.
- **A poll step keeps its state in the object store**, not in history, because a status URL can
  carry a key (Azure's `statusQueryGetUri` does).
- **Suspending from inside an `asyncio.TaskGroup`** arrives as a `BaseExceptionGroup` and fails the
  step as a configuration error: a step suspends once, after its concurrent work is done.
- **Hygiene around the token.** An hourly system sweep revokes a `prepared` token whose activity
  died (a Wait's token excepted, since it is minted early by design) and deletes rows 30 days after
  they expire, with their bodies. The resume route limits each client address and each token. The
  token is redacted from the application's and Caddy's access logs, because it is a bearer
  capability in the URL path.
- **The live editor** learns about a waiting step only through the `step_waiting` stream event. A
  test checks that every event the run reducer handles is also subscribed to.

## Alternatives considered

- **Async activity completion, patched** (heartbeat off and a Temporal retry cap of 1 for callback
  steps). Rejected for the crash-detection gap and the second back-end (points 1 and 3 above).
- **A new run status, `waiting`**, alongside `awaiting_human`. Rejected: it ripples through
  `lifecycle.py`, the `/v1` status set and every filter, for a state a step event already
  expresses.
- **Polling inside one long activity with heartbeats.** Rejected: it holds a worker slot for the
  whole wait, which can be days for Durable Functions.
