# What is Tamtree

Tamtree runs workflows for you. A workflow is a series of steps that does a job from start to finish: it fetches data, asks an AI model to read or write something, sends a message, or calls your own code. It starts on its own, or when you click Run.

!!! info "Before you start"
    For anyone new to Tamtree. Takes about 5 minutes.

## How a workflow runs

Every workflow starts with a [trigger](key-ideas.md#trigger). The trigger decides when the workflow runs: when you click Run, on a schedule, when another system sends a web request, or when new data appears somewhere. Each time the trigger fires, Tamtree starts a run. The run goes through the workflow's steps and records what each one did, so you can look back at it later. Tamtree keeps a run going if one of its servers restarts partway through.

```mermaid
flowchart LR
    T["Trigger<br/>(click, schedule,<br/>web request, new data)"] --> R["Run starts"]
    R --> S1["Step"] --> S2["Step"] --> S3["Step"]
    S3 --> O["Result"]
    S2 -. "can pause and ask a person" .-> P(("Person"))
    P -.-> S2
```

## Two kinds of workflow

A [pipeline](key-ideas.md#pipeline) runs fixed steps in the order you draw them. When you create a workflow, the app calls this choice "Step by step". Use it for jobs that should happen the same way every time, such as copying new rows from one system to another. A pipeline never loops back to an earlier step, so you can see the whole path a run will take before it starts.

A [crew](key-ideas.md#crew) has an AI agent in charge. The app calls this choice "AI crew". The lead agent decides the steps as it goes and can hand parts of the job to other agents in the crew. Use it when the steps depend on what the agent finds, such as answering customer questions in a chat.

You can combine them. A pipeline can use a crew as one of its steps, and an agent in a crew can run a pipeline as one of its [tools](key-ideas.md#tool).

## Agents and models

An agent is an AI helper you set up once and reuse. It has instructions, a model to think with, and the [tools](key-ideas.md#tool), [skills](key-ideas.md#skill) and [knowledge bases](key-ideas.md#knowledge-base) it is allowed to use. Several crews can share one agent. When you change the agent, every crew that uses it gets the change the next time it runs.

Agents and AI steps call a model, such as Claude or GPT, through a [model profile](key-ideas.md#model-profile). To make one, you need an account with a model provider, such as Anthropic or OpenAI, and an API key from that account. The profile holds the provider, the model and the key. The provider bills your account directly.

## Where everything lives

Everything you build belongs to a [workspace](key-ideas.md#workspace): workflows, agents, runs, [credentials](key-ideas.md#credential) (saved logins for other services) and documents. Nothing is shared between workspaces. The people in a workspace are its members, and each member has a role that decides what they can do.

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

Tamtree can check work in three ways before it reaches anyone. While a workflow runs, an [approval](key-ideas.md#approval) step can pause it before a risky action until a person approves or rejects it. Before a new version of a workflow goes live, it can be required to pass a set of test runs that check its answers, called [evaluations](key-ideas.md#evaluation). And an admin can set [trust rules](key-ideas.md#trust-rules) on the Trust page, which check what agents produce before anyone sees it.

## Next

- [Key ideas](key-ideas.md) explains every term these guides use.
- [Try it on your computer](try-it.md) starts Tamtree on your own machine.
- [Your first workflow](first-workflow.md) builds and runs a small workflow in about ten minutes.
