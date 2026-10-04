# Evaluations

Write test conversations that a workflow must pass, and stop a new version from going live if it does worse than before.

!!! info "Before you start"
    For people who build and publish workflows. You should know how to [publish a workflow](../workflows/editor-basics.md#publish-and-turn-it-on). Takes about 15 minutes.

## What it is

An [evaluation](../../get-started/key-ideas.md#evaluation) suite is a set of test conversations, called checks. Each check gives the workflow a message, as a customer would, and says what must be true about the answer. Tamtree runs the checks and scores the result.

Attach a suite to a workflow with a pass mark, and that workflow cannot publish a version that scores below it. A change that makes answers worse is caught before anyone sees it.

```mermaid
flowchart LR
    C["Checks<br/>written by hand,<br/>from runs, from thumbs-down"] --> S["Suite"]
    S -- "Run suite" --> R["Score, e.g. 92%"]
    P["Publish a new version"] --> G{"Score at or above<br/>the pass mark?"}
    G -- "yes" --> L["Version goes live"]
    G -- "no" --> B["Publish blocked"]
```

The app lists suites on the **Evaluations** page.

## Create a suite

1. Open **Evaluations** and click **New suite**.
2. Give it a *Name*, such as *Refund answers*, and say *What does it protect?*
3. Click **Create suite**.

## Write checks

On the suite's page, under *Test conversations*, click **Write your first check** (later, **Write another check**).

1. Give the check a *Name*.
2. Under *What does the customer say?*, write the message to send.
3. Under *What must be true about the answer?*, add one or more rules. A rule can be judged by an AI model (describe in words what a good answer does), or be a plain *must say* or *must not say* check for exact text. Click **Add another rule** for more.
4. Click **Create check**.

Each check shows where it came from: *written by hand*, *from a real run* (added with **Add to eval suite** on a run's page), or *from a thumbs-down* (added automatically from bad user feedback; see [Feedback and suggested fixes](feedback-and-proposals.md)).

The *Grading model* is the model that judges the rules written in words. It falls back to the *Workspace default*.

## Run a suite

Under *Runs* on the suite's page, choose a workflow from *Choose a workflow…* and click **Run suite**.

Tests run in pretend mode: no real emails, refunds or messages are sent.

Each run of the suite appears as a row, *{workflow} · v{n}*, with its score as a percentage (or *running…* or *failed*). Open it to see *Pass* or *Fail* for each check. The side panel shows the *Last run*: its score, the version tested and when.

## Stop worse versions going live

Under *Publishing gate* on the suite's page:

1. Click **Gate a workflow** and pick the workflow.
2. Set the *Pass mark %*.
3. Click **Attach**.

The workflow is now listed with *Needs ≥ N%*. From then on, when someone publishes it, Tamtree runs the suite first. The **Publish** button says **Gating…** while it runs. A version that scores below the pass mark is not published, and the editor says *Publish blocked — this version didn't meet its eval gate and was not activated.* <!-- docs-lint: quote -->

Checks created from thumbs-down feedback go into a suite called *User feedback*. That suite only blocks publishing once you attach it to a workflow with a pass mark, like any other.

## Next

- [Watching your workflows run](watching-runs.md) shows **Add to eval suite** on a run's page.
- [Feedback and suggested fixes](feedback-and-proposals.md) covers how user ratings become checks.
