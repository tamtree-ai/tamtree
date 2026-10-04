# How Tamtree works

Get a working picture of Tamtree's moving parts, how a run travels through them, and why they are arranged this way, before you read the [architecture document](../../architecture.md).

!!! info "Before you start"
    For people about to change Tamtree itself. It helps to have used the app once ([Your first workflow](../../get-started/first-workflow.md)). About 15 minutes.

The architecture document is the authoritative specification, and it is long. This page explains the same system in plain words and points to the section of the architecture document that covers each part, written as §N (section N).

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

Tamtree is built from a few roles, all from **one image**. The command a container starts with picks its role (§4, §18.2):

| Role | What it does |
|---|---|
| `api` | Answers every HTTP request from the app, the API and widgets, and streams live run updates. It never runs a step and never calls a model. |
| `webhook` | Receives `POST /webhook/*` from outside systems, checks limits and signatures, starts the run, and replies `202`. |
| Workers | Run the steps. Each worker polls named Temporal task queues: `tq-default` and `tq-io` for ordinary steps, `tq-crew` and `tq-heavy` for agents and crews, which need the most memory and are the only ones holding model provider keys. A separate system worker in the `tamtree-system` namespace runs background work: knowledge-base ingestion, evaluations, scans and clean-ups. |

`tamtree all` runs `api`, `webhook`, one runs worker and one system worker as four processes in one container, which is the default Docker Compose setup. On Kubernetes, the chart runs each role as its own Deployment and splits the workers into pools that scale on their own queue's backlog. The boundaries are the same in both setups, so moving between them is a change of configuration, not of code. See [Self-hosting](../../self-hosting/index.md#setups).

## How a run travels

1. **A run starts.** A person, a schedule, a webhook or an API call asks for a run. `api` or `webhook` tells Temporal to start a workflow and returns at once.
2. **Temporal decides.** The workflow code (`PipelineWorkflow` for a pipeline, `CrewWorkflow` for a crew) is pure decision logic: it never touches the network or the database itself (§6). It schedules each step as an *activity* on a task queue.
3. **A worker does the step.** The worker picks up the activity, runs the node, writes the result to Postgres and any large data to the object store, and reports back to Temporal.
4. **The run is watched live.** Workers publish lifecycle events to Redis streams; `api` reads them and streams them to the browser. These events are for watching only. The record of what happened is Postgres and Temporal's history (§6.10).
5. **Failures are retried safely.** If a worker dies mid-step, Temporal gives the step to another worker. Idempotency keys stop a retried step from repeating its side effects (§6.4).

Three details matter as soon as you change the engine:

- **The step order is computed when the workflow is saved.** The saved definition carries `nodes_in_order`, and the engine checks it against the node list. Nothing re-derives it at run time (§6.3).
- **Data between steps stays out of Temporal's history.** Temporal records only references; the items themselves live in the object store. This keeps workflow histories small (§6.2).
- **A workflow is a pipeline or a crew.** `flow_type` is `pipeline` or `crew`. A pipeline runs its graph of steps; a crew is a team of agents built on `deepagents`, which runs on LangGraph (§6, decision D9). The field leaves room for a third, cyclic kind later.

## What keeps tenants and workspaces apart

Every workspace's data is separated in the database itself, as well as in the code:

- **Row-level security.** Every tenant table carries `workspace_id`, and Postgres policies hide other workspaces' rows (§7, §10).
- **Logins that cannot bypass it.** Tamtree connects to Postgres as `tamtree_app`, `tamtree_engine` or `tamtree_threads`, none of which owns the database or can bypass row-level security. In production it refuses to start with a superuser login.
- **Least privilege per role.** Only the AI workers hold model keys and can read stored conversations (§10.3), and `api` holds no provider credentials at all (§4).
- **The App Runtime.** User code (Code steps and Apps) can run in a pod of its own for each workspace, reached only from the workers over mTLS. The pod holds no database credentials and no model keys, and never calls back into Tamtree (§4, edge ⑦; decision D16). On a hosted instance this is the only place code runs; see [SaaS reference architecture](../../self-hosting/advanced/saas-reference.md#code-on-hosted-the-app-runtime).

## What protects published work

Several checks stand between an edit and something that runs for real:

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
