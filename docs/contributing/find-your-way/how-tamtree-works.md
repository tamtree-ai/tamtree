# How Tamtree works

Learn how a run moves through Tamtree's parts, and why they are arranged this way, before you read the [architecture document](../../architecture.md).

!!! info "Before you start"
    For people about to change Tamtree itself. It helps to have used the app once ([Your first workflow](../../get-started/first-workflow.md)). About 15 minutes.

The architecture document is the authoritative specification, and it is long. References such as §6.4 point to its sections. Codes such as D9 are numbered decisions, listed in its §1.

## The big picture

```mermaid
flowchart TD
    C["Browser, widget, API client,<br/>external system"] --> A["api / webhook<br/>HTTP in, never does the work"]
    A -- "start, signal, cancel" --> T["Temporal<br/>decides what runs next"]
    T -- "task queues" --> W["Workers<br/>run the steps"]
    W --> D[("Postgres, object store")]
    W -- "events" --> R["Redis streams"]
    R -- "live updates" --> A
    W -. "code, over mTLS" .-> P["Workspace App Runtime pod"]
```

Tamtree runs as a few services, all from one image. The command a container starts with picks the service (§4, §18.2):

| Service | What it does |
|---|---|
| `api` | Answers every HTTP request from the app, the API and widgets, and streams live run updates. It never runs a step and never calls a model. |
| `webhook` | Receives `POST /webhook/*` from outside systems, checks limits and signatures, starts the run, and replies `202`. |
| Workers | Run the steps. Each worker polls named Temporal task queues: `tq-default` and `tq-io` for ordinary steps, `tq-crew` and `tq-heavy` for agents and crews, which need the most memory and are the only ones holding model provider keys. A separate system worker, in its own Temporal namespace `tamtree-system`, runs background work: knowledge-base ingestion, evaluations, scans and clean-ups. |

`tamtree all` runs `api`, `webhook`, one worker for runs and one system worker as four processes in one container, which is the default Docker Compose setup. On Kubernetes, the chart runs each service as its own Deployment and splits the workers into pools that scale on their own queue's backlog. The boundaries are the same in both setups, so moving between them needs only a change of configuration. See [Self-hosting](../../self-hosting/index.md#setups).

## How a run travels

1. **A run starts.** A person, a schedule, a webhook or an API call asks for a run. `api` or `webhook` tells Temporal to start a workflow and returns at once.
2. **Temporal decides.** The workflow code (`PipelineWorkflow` for a pipeline, `CrewWorkflow` for a crew) is pure decision logic: it never touches the network or the database itself (§6). It schedules each step as an *activity* on a task queue.
3. **A worker does the step.** The worker picks up the activity, runs the node, records the step in Postgres, stores the items it produced in the object store, and reports back to Temporal.
4. **The run is watched live.** Workers publish lifecycle events to Redis streams; `api` reads them and streams them to the browser. Nothing reads business state from these events; the record of what happened is Postgres and Temporal's history (§6.10).
5. **Failures are retried safely.** If a worker dies mid-step, Temporal gives the step to another worker. Each step's writes are keyed by its run and step, and side-effecting tool calls carry idempotency keys, so a retried step does not repeat what already happened (§6.4, §6.5).

When you change the engine, keep these in mind:

- **The step order is computed when the workflow is saved.** The saved definition carries `nodes_in_order`. Validation rejects a definition whose `nodes_in_order` does not list every node exactly once, and nothing re-derives the order at run time (§6.3).
- **Data between steps stays out of Temporal's history.** Temporal records only references; the items themselves live in the object store. This keeps workflow histories small (§6.2).
- **A workflow is a pipeline or a crew.** `flow_type` is `pipeline` or `crew`. A pipeline runs its graph of steps; a crew is a team of agents built on `deepagents`, an agent library that runs on LangGraph (§6, decision D9). The field leaves room for a third, cyclic kind later.

## What keeps workspaces apart

A workspace is the unit of separation: on a hosted instance each customer, or tenant, has one or more. Their data is separated in the database itself:

- **Row-level security.** Every table holding workspace data carries `workspace_id`. Tamtree sets the current workspace on each database transaction (`app.workspace_id`), and Postgres policies hide every row from any other workspace (§7, §10). A query that forgets its filter therefore returns nothing extra; what the policies rely on is Tamtree setting the right workspace for each transaction.
- **Logins that cannot bypass it.** Tamtree connects to Postgres as `tamtree_app`, `tamtree_engine` or `tamtree_threads`, none of which owns the database or can bypass row-level security. In production it refuses to start with a superuser login.
- **Least privilege per service.** Only the workers for agents and crews hold model keys and can read stored conversations (§10.3), and `api` holds no provider credentials (§4). This holds on Kubernetes, where each service runs separately; in the all-in-one container, every process shares one environment.
- **The App Runtime.** Code that users write (Code steps and Apps) can run in a pod of its own for each workspace, reached only from the workers over mTLS. The pod holds no database credentials and no model keys, and never calls back into Tamtree (§4; decision D16). On a self-hosted instance, Code steps otherwise run in a sandbox on the worker. On a hosted instance the App Runtime is the only place users' code runs; see [SaaS reference architecture](../../self-hosting/advanced/saas-reference.md#code-on-hosted-the-app-runtime).

## What protects published work

These checks stand between an edit and something that runs for real:

- **Quarantine.** A skill is scanned after every save, and one that fails the scan is quarantined: no agent can use it until it is fixed ([Skills](../../user-guide/agents-and-ai/skills.md)).
- **The eval publishing gate.** A workflow can be tied to an evaluation suite, and a version that scores below the pass mark is not published ([Evaluations](../../user-guide/runs/evals.md)).
- **Mandatory policies.** An admin can make a policy apply to every agent in the workspace, with no way to opt out ([Personas and trust rules](../../user-guide/agents-and-ai/personas-and-policies.md)).

## How Tamtree is extended

The kernel ships no nodes, detectors or judges of its own. Every one, including the built-in set, registers through the same plugin registry, by entry-point group (§17.7, §20). There are two ways to extend Tamtree:

- **Declarative extensions:** connectors, canvas steps and polling triggers written as YAML and installed from a template package. They are data that Tamtree's own code interprets, so they need no restart and work on hosted instances.
- **Code plugins:** Python packages installed into the image by an operator. They can do anything a built-in pack does, and run inside Tamtree's process.

[What runs where](../../developer-guide/package/what-runs-where.md) sets out every level between the two, and [Where a change goes](where-a-change-goes.md) tells you which extension family or core file a change belongs in.

## Next

- [Repository map](repo-map.md): which package holds which part.
- [Engine](../deep-dives/engine.md) and [Temporal](../deep-dives/temporal.md): the run path in detail.
- [Data model](../deep-dives/data-model.md): tables, owners and row-level security.
- [Architecture](../../architecture.md): the specification. Start with its [reader's map](../../architecture.md#readers-map).
