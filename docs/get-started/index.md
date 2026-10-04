# What is Tamtree

Tamtree runs workflows for you. A workflow is a series of steps that does a job from start to finish: it fetches data, asks an AI model to read or write something, sends a message, or calls your own code. It starts on its own, or when you click Run.

!!! info "Before you start"
    For anyone new to Tamtree. You need nothing installed to read this page. About 5 minutes.

## How a workflow runs

Every workflow starts with a trigger. The trigger decides when the workflow runs: when you click Run, on a schedule, when another system sends a web request, or when new data appears somewhere. Each time the trigger fires, Tamtree starts a run. The run goes through the workflow's steps and records what each one did, so you can look back at it later.

```mermaid
flowchart LR
    T["Trigger<br/>(click, schedule,<br/>web request, new data)"] --> R["Run starts"]
    R --> S1["Step"] --> S2["Step"] --> S3["Step"]
    S3 --> O["Result"]
    S2 -. "can pause and ask a person" .-> P(("Person"))
    P -.-> S2
```

## Two kinds of workflow

When you create a workflow, you pick one of two kinds.

A pipeline runs fixed steps in the order you draw them. In the app this choice is called "Step by step". Use it for moving data, sending notifications and keeping two systems in sync. A pipeline never loops back to an earlier step, so you can see the whole path a run will take before it starts.

A crew has an AI agent in charge. In the app this choice is called "AI crew". The lead agent decides the steps as it goes and can hand parts of the job to other agents in the crew. Use it for chat, research and tasks that need judgement.

You can combine them. A pipeline can use a crew as one of its steps, and an agent in a crew can run a pipeline as a tool.

## Agents and models

An agent is an AI helper you set up once and reuse. It has instructions, a model to think with, and the tools, skills and documents it is allowed to use. Several crews can share one agent. When you change the agent, every crew that uses it gets the change the next time it runs.

Agents and AI steps call a model, such as Claude or GPT, through a model profile. A model profile holds which provider to call, which model to ask for and the key that lets you in. Your workspace pays the provider directly.

## Where everything lives

Everything you build belongs to a workspace: workflows, agents, runs, credentials and documents. Nothing is shared between workspaces. The people in a workspace are its members, and each member has a role that decides what they can do.

```mermaid
flowchart TB
    W["Workspace"] --> F["Workflows"]
    W --> A["Agents"]
    W --> M["Model profiles"]
    W --> C["Credentials"]
    W --> K["Knowledge bases"]
    F -- "each start makes a" --> Run["Run"]
    F -- "a crew is led by" --> A
    A -- "thinks with" --> M
    A -- "searches" --> K
    F -- "steps sign in with" --> C
```

## Checks before anything goes out

A workflow can stop before a risky step and ask a person to approve or reject it. The run waits until someone answers.

Before a new version of a workflow goes live, you can require it to pass a set of test conversations, called evaluations.

Rules on the Trust page check what agents do before anyone sees the result.

Tamtree runs workflows on Temporal, a system that keeps a run going when a server restarts.

## Next

- [Key ideas](key-ideas.md) explains every term these guides use.
- [Try it on your computer](try-it.md) starts Tamtree on your own machine.
- [Your first workflow](first-workflow.md) builds and runs a small workflow in about ten minutes.
