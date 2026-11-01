# Workflows that work together

Split a large job into several workflows, and choose how they call each other.

!!! info "Before you start"
    For people who build workflows. Read [Pipelines and crews](pipelines-and-crews.md) first. Takes about 15 minutes.

## What it is

Most real jobs take several workflows. Customer onboarding, for example, is often three to six: one that catches the sign-up from a webhook, a pipeline that adds details and files it, a crew that writes the welcome note, one that handles errors, and a weekly report on a schedule.

Choose how to connect them by asking one question: who decides what happens next? Either a path you drew decides, or an agent decides while it runs. Any of the patterns below can call an AI model, so "is this AI work?" does not help you choose.

| Who decides what happens next | Pattern | Build it with |
|---|---|---|
| A path you drew, with one step that needs judgement | Crew as a step | the Crew step |
| An agent, using fixed procedures | Pipeline as a tool | the `run_pipeline` tool on an agent |
| A path you drew, repeated until a condition is met | Loop | the Loop step and workflow variables |

```mermaid
flowchart TB
    subgraph A["Crew as a step"]
        direction LR
        a1["Fetch"] --> a2["Crew:<br/>decide the team"] --> a3["File ticket"]
    end
    subgraph B["Pipeline as a tool"]
        direction LR
        b1["Agent"] -- "run_pipeline" --> b2["Refund pipeline"]
        b2 -- "result" --> b1
    end
```

You can nest them in any combination: a pipeline can run a crew that calls a pipeline. Nesting stops at three levels, so a workflow that calls itself by mistake fails with a clear error instead of running for ever.

## Crew as a step

Use this when most of the job follows a fixed order and one step needs judgement, such as "read this ticket and decide which team owns it" or "draft a reply in our voice".

Your workflow is a pipeline. It fetches, branches, writes and notifies in an order you chose and can check. At the step that needs judgement, add a Crew step. It runs a whole crew as one step. The crew's final answer becomes the step's output, and the steps after it read that output like any other. The agent's tool calls, retries and reasoning all happen inside the step. On the canvas it is one box with one input and one output.

Pick the crew from the step's **Crew** list. Only published crews can run. If you haven't built the crew yet, choose **＋ New crew…**: it creates one, opens it in a new tab, and selects it in the step. Publish it there and it becomes runnable here.

The crew reads its opening message from the items the step receives: their `message`, `text` or `prompt` field, or the whole item as JSON. A Manual trigger sends an empty item, so put a Set Fields step before the Crew step to give it a `message`. A crew that gets an empty input fails straight away, before any model is called, and the error says what to add.

By default the answer is a paragraph, in a field called `answer`. When the next step needs fields instead, such as a team name and a priority, fill in the Crew step's **Answer shape**. Add the fields by hand, or paste an example answer and choose **Generate from sample**. The crew then answers with exactly those fields, and the steps after it can pick them from **Insert data** before anything has run, for example `{{ $json['team'] }}`. If an answer doesn't fit the shape, the crew gets one chance to fix it, and then the step fails and says which field was wrong. The Agent step has the same setting.

## Pipeline as a tool

Use this when the work is open-ended but each action must be exact.

Here the agent decides what to do next, and the things it can do include your pipelines. Give an agent the `run_pipeline` tool and it can run a published workflow by its id, wait for the answer and use it.

This stops an agent from making up anything that matters. A refund policy, a setup sequence, or a report that must come out the same way every time are pipelines, and they run the same way every time. The agent chooses when to run one; it does not decide what "issue a refund" means.

## Loop

Use this when the job is "do this again until X", and X is a condition you can write down. You do not need an agent for that. The Loop step runs a body workflow again and again, once per batch of items or while a condition on the last pass's output is true. [Pipelines and crews](pipelines-and-crews.md#2-the-loop-step) covers it in full, including how to build a state machine.

## One workflow running another

Two pipelines connect with one step and one trigger.

```mermaid
flowchart LR
    subgraph Parent["Parent workflow"]
        p1["Step"] --> p2["Run Sub-workflow"] --> p3["Step"]
    end
    subgraph Child["Child workflow"]
        c1["Sub-workflow Trigger<br/>checks the input"] --> c2["Steps"] --> c3["Return"]
    end
    p2 -- "items" --> c1
    c3 -- "output" --> p2
```

### The call

The Run Sub-workflow step runs another workflow as one step. The other workflow's output becomes this step's output, so you can put it anywhere in a pipeline, including last. The Crew step works the same way for a crew.

### Being called

The workflow being called starts with a Sub-workflow Trigger. On this trigger you describe the input it expects (`input_schema`), and Tamtree checks the incoming items against it before the child starts. If they do not match, the call fails with a message naming the problem, and the child does not run on data it cannot use.

This is the only trigger that enforces its input. On every other trigger the description is a hint, so the editor can offer real field names to pick from.

Describing the input is the reason to use this pattern. "Workflow B happens to expect an `order_id`" becomes something Tamtree checks and the editor shows you.

### Saying what came back

End the called workflow with a Return step to say what it produced and how it went. Without one, the caller reads back the output of whichever step came last. [Pipelines and crews](pipelines-and-crews.md#saying-how-a-pass-went-the-return-step) explains Return.

### When it fails

A workflow that starts with an Error Trigger runs when a workflow that names it as its error handler fails. It receives what went wrong. One error workflow can serve several others.

### Running another workflow without waiting

Run Sub-workflow always waits for the child to finish and passes on its output. There is no way to start a child and move on.

If you need that, end the parent with a step that sends a web request to the child's Webhook Trigger. It works, but you lose the input check, and the parent cannot tell whether the child ever ran.

## Why it works this way

People sometimes ask for one canvas that mixes fixed steps and agents freely. Tamtree does not offer one. A pipeline's promises depend on its path never looping back: the order is fixed when you save, each step has one output per run, and branches know whether anything reached them. An agent's reasoning loop breaks all three, which is what makes it good at its job. A canvas that mixed them step by step would lose both sets of promises. The three patterns above can express anything a mixed canvas could, and each keeps its own promises.

If starting a child without waiting becomes a real need, the plan is a *wait for completion* setting on the existing Run Sub-workflow step, so existing workflows would not change.

## Summary

| You need | Use |
|---|---|
| A fixed path with one judgement step | Crew step |
| An agent that acts only through exact procedures | `run_pipeline` tool |
| Repetition until a condition is met | Loop step |
| One workflow calling another, with its input checked | Run Sub-workflow and Sub-workflow Trigger |
| A workflow that handles another's failures | Error Trigger |
| A clear result from a called workflow | Return step |
