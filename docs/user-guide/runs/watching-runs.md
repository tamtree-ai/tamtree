# Watching your workflows run

Find a run, see what each step and agent did, follow a run live, and control what Tamtree records.

!!! info "Before you start"
    For anyone who runs workflows. You need a workflow that has run at least once. Changing what the workspace records needs the admin [role](../../get-started/key-ideas.md#member-and-role). Takes about 15 minutes.

## What it is

Tamtree records everything your workflows and agents do: every step, every model call, every trust-rule decision. It keeps that record on your own servers. Nothing is sent anywhere else unless your [operator](../../get-started/key-ideas.md#operator), or a workspace admin, connects an outside platform.

| When you want to know | Go to |
|---|---|
| How is everything doing this month: spend, activity, quality? | **Dashboard** |
| Which runs happened, and which failed? | **Runs** |
| What exactly did this run do: steps, timing, the agent's reasoning, prompts? | a run's own page |
| What is this run doing right now? | a run's page, while it is running |
| Is anything getting worse or getting blocked? | the Dashboard's quality figures and the **Trust** page |

```mermaid
flowchart LR
    D["Dashboard<br/>the big picture"] --> R["Runs<br/>find the run"]
    R --> P["Run page<br/>step by step"]
    P --> A["What the agent did<br/>down to one prompt"]
```

## The Dashboard

The Dashboard shows your workspace at a glance over 7, 30 or 90 days: runs and failures over time, spend (tokens and cost, by model and by workflow), how long runs take, and the quality score of your published workflows from ongoing automatic checks. When something looks wrong, go to **Runs** to find the cause.

## Find a run

**Runs** lists every run in the workspace. Narrow it down with:

| Filter | Choices |
|---|---|
| Only runs that failed | a one-click checkbox |
| Workflow | *All workflows*, or one |
| Status | *Any status*, *Done*, *Failed*, *Running*, *Waiting for you*, *Stopped* |
| Checks | *Any checks*, *Checks acted* (a trust rule did something to the run), *Blocked*, *Sent to a human*, *Flagged* |
| Time | *Last 7 days*, *Last 30 days* (the default), *Last 90 days*, *Any time* |

The columns show each run's workflow, status, checks, who or what started it, when, how many steps, how long it took and what it cost. In the Runs list, a run that is still going has an empty cost; the list fills it in when the run ends. On the run's own page, the cost counts up as it goes. *Checks* are the [trust rules](../agents-and-ai/personas-and-policies.md#trust-rules) from the Trust page, and what they did to the run.

To find runs waiting for someone to approve them, set Status to *Waiting for you*. There is no separate inbox; members can ask for an email when a run is waiting or fails (see [Notification emails](../workspace/settings.md#notification-emails)). Developers can have Tamtree tell their own app instead; see [API](../../developer-guide/connect/api.md#approvals-waiting-on-a-person).

The filters are part of the page address, so you can bookmark "failures in the last week" or send the link to a teammate, who sees the same list. The browser's back button steps back through your filters.

A *Needs your attention* strip at the top lists triggers that are failing, each with a **Fix** button.

## A run's page

Open any run to see everything it did, whether it finished seconds or months ago.

![A workflow run's detail page: progress, duration and usage tiles, a per-step timeline bar, the step-by-step list on the left, and one step's output on the right](../../assets/screenshots/run-detail-light.png#only-light)
![A workflow run's detail page: progress, duration and usage tiles, a per-step timeline bar, the step-by-step list on the left, and one step's output on the right](../../assets/screenshots/run-detail-dark.png#only-dark)

From top to bottom:

1. The header, with the main button for the run's state: **Stop run** while it runs, **Review the decision** when it waits for an approval, **Take me to the problem** when it failed, or **Download the output** when it is done. **Open workflow** opens the workflow it ran.
2. A banner when the run is waiting for [an approval](approvals.md) or has failed.
3. Tiles for the result, the time taken, the items produced and the cost.
4. *The run, start to finish*: two views, *Map* and *Timing*, with every step as a bar, showing when it started, how long it took, and how it ended (green done, red failed, grey skipped). Long bars are slow steps; the red bar is where things stopped. A step whose time was never measured gets a marker instead of a bar. Click a bar to open that step.
5. *What the agent did*, for runs with an agent (see below).
6. *Step by step*: pick a step on the left and read what it received and produced on the right.
7. *Run details*, folded: what it cost (total, tokens and per model), safety checks, which version of the workflow ran, what started it, and the timing.

A crew run is one agent working in a loop, not a series of steps, so it has no step bars or step list. It starts with what the agent did instead. Everything else works the same.

There is no button to run the same run again. To run a workflow again, start it from the editor or its trigger.

### One step

Each step in *Step by step* shows how long it took and, for steps that called a model, which model, how many tokens and what it cost. Select a step to see its tabs:

| Tab | Shows |
|---|---|
| Output | the items it produced, exactly as the next step received them. Switch between *Readable* and *JSON*. |
| Input | what it received |
| Logs | anything it printed |
| Values | the workflow variables as they stood at that step |
| Agent | for agent and crew steps, what the agent did |

A failed step shows its error in plain words, with **Copy the error**. Each step also has **Download this step's output**, **See this step in the workflow**, and **Pin output**: the step then keeps this output and stops running on test runs, so you can work on the steps after it ([more on pinning](../workflows/editor-basics.md#pin-a-steps-output)).

To turn what went wrong into an improvement:

- **Add to eval suite** saves the step as a test case (*Save as test case*), so the same problem is caught next time. See [Evaluations](evals.md).
- **Suggest a fix** proposes a change to the instructions (*What went wrong in this run?*). The change goes through the normal publish check before it reaches anything live. See [Feedback and suggested fixes](feedback-and-proposals.md).

### What the agent did

*What the agent did* replays an agent's work, round by round. On a crew run it is near the top of the page, because the whole run is one agent's work. On a [pipeline](../../get-started/key-ideas.md#pipeline), it is in the *Agent* tab of each Agent step and Crew step (a pipeline step that runs a whole crew).

| Entry | Shows |
|---|---|
| Thinking | a short summary of what the agent decided to do next |
| Action | the tool it called, or the crew member it handed work to |
| Result | what came back, summarised |
| Trust rules | any rule that acted, and what it did (redacted, blocked, sent to a human…) |
| Waiting for you | where the run paused for a person, and what it asked |

In a crew run, each entry is labelled with the member who did it, so you can follow each one separately.

Model calls appear with their model, tokens, cost and time. If the workspace records prompts (see below), **View prompt & response** shows the exact messages sent to the model and its exact reply. Use it to see exactly what the agent was sent when it says something strange. If recording is off, the page says *Prompt capture is off for this workspace* and how to turn it on.

Runs from before agent traces existed, or older than the workspace keeps traces for, say *No agent trace was recorded for this run.* The steps and their output are still there.

## Watch a run live

Open a run while it is working, and the page follows along: steps appear as they start, the bars grow, token and cost totals count up, and the agent's entries arrive as it thinks and acts. You do not need to refresh. Chat crews also show their reply word by word in the chat. In the editor, the run drawer shows the same steps while you test.

## Quality and safety

- Trust-rule decisions appear in *What the agent did* and in the activity feed on the **Trust** page, so you can see why something was blocked.
- Automatic quality checks score a sample of your live runs, and the Dashboard warns you when a workflow's quality falls below the score it had when it was published. The share of runs graded and when to alert are set under *Live quality watch* on the **Feedback** page.
- A thumbs-down from a user becomes a test case automatically, and you can add a test case or suggest a fix from any step. No fix reaches a live workflow without passing its evaluations.

## What the workspace records

Admins set this on **Settings → Observability**, under *Workspace tracing*:

- **Record prompts and replies** is off by default. Turned on, Tamtree keeps each model call's full prompt and reply for *View prompt & response*. Anyone who can see a run's step output can then see its prompts too, so only turn it on if that is acceptable for the data your workflows handle. It applies from the moment you turn it on; earlier runs have no prompts to show.
- *Keep the trace for … days* sets how long the detailed trace (the agent's reasoning and recorded prompts) is kept: 30 days by default, up to 365. After that it is deleted. Runs, steps, output, costs and audit records are kept for longer, on their own schedule.
- Erasing a person's data removes their runs' traces and recorded prompts along with everything else.
- Every change to these settings is recorded in the audit log.

The same page shows *Where traces go*, which your operator sets. With nothing set up it says traces stay on this machine. **Send a test trace** checks a connection. Operators set this up with [Sending traces to another platform](../../self-hosting/keep-it-running/tracing.md).

### Send this workspace's traces to your own platform

If your operator has allowed it, admins can also send this workspace's traces to a platform of their own, in addition to wherever the operator sends them. The section is *Your own platforms*.

1. Click **Add a platform**.
2. Pick the *Platform* (Langfuse, LangSmith, Datadog, Honeycomb, Grafana Tempo or plain OTLP), give it a *Name*, the *Endpoint*, and a *Credential* from the workspace's credentials.
3. Click **Add platform**, then **Test**.

Each platform has an *Enabled* switch, *Include prompt text*, **Test** and **Remove**. Prompt text is only sent when *Include prompt text* is on, and only for prompts the workspace already records; otherwise only steps, timings, tokens and check results are sent. Tamtree shows and logs only the endpoint's host, never the full address or the credential. Only admins can see this list, every change goes to the audit log, and a change takes up to a minute to apply everywhere.

Any platform that accepts OpenTelemetry works through the plain OTLP option, even if it is not in the list.

## Common questions

Why can I not see prompts on an old run after turning recording on? Recording starts when you turn it on. Earlier runs did not keep their prompts.

Why did an agent trace disappear after a month? The workspace keeps traces for a set number of days. The run, its steps, output and cost are still there. Raise *Keep the trace for … days* if you need traces for longer.

Does recording slow runs down? No. Tamtree writes trace entries in the background, and a problem storing or sending them never makes a run fail.

## Next

- [Stopping to ask a person](approvals.md) covers runs waiting for an approval.
- [Evaluations](evals.md) turns problem runs into tests.
- [Sending traces to another platform](../../self-hosting/keep-it-running/tracing.md) is for operators.
