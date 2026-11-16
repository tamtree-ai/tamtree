# Feedback and suggested fixes

See what real users think of your agents' answers, and turn a bad answer into a change that has to pass your tests before it goes live.

!!! info "Before you start"
    For people who look after workflows once they are live. You need workflows that have run. Ratings only arrive when your own app sends them; see the developer note below. Takes about 10 minutes.

## What it is

Three parts of Tamtree work together as one loop:

- the **Dashboard** shows what the workspace is doing and what it costs;
- **Feedback** shows how real people rated finished runs;
- **Suggested fixes** turns "this step went wrong; the instructions should say X" into a change to a draft.

```mermaid
flowchart LR
    R["A run"] --> F["A user rates it<br/>👎 2 or below"]
    F -- "automatically" --> T["Test case in the<br/>User feedback suite"]
    R -- "Suggest a fix" --> S["Suggested fix"]
    S -- "Apply to draft" --> D["Draft workflow"]
    D -- "Publish: must pass<br/>its evaluations" --> L["Live"]
    T -. "checked on publish<br/>once attached" .-> D
```

Bad feedback becomes a test case automatically, and a test case stops the same problem from coming back.

## Feedback

The **Feedback** page lists ratings on finished runs, from 1 to 5 stars or thumbs up and down, with any comment. The tabs are *All feedback*, *Needs review* and *Happy*. At the top it counts *Responses rated*, *Happy*, *Needs review* and *Turned into test cases*. **See full run** opens the run that was rated.

Ratings arrive through the API: your own app sends them, for example from a thumbs up and down under each answer. Until something sends them, the page says *Nothing here yet*.

A rating of 2 or below automatically adds a test case to a suite called *User feedback*, built from what started that run. The row then shows *✓ test case added*. Tamtree adds at most one test case per run. It always keeps the rating, even when there was nothing to build a test case from, so you never lose the signal.

The *User feedback* suite only blocks publishing once you attach it to a workflow with a pass mark; see [Evaluations](evals.md#stop-worse-versions-going-live). Adding test cases collects the evidence; attaching the suite makes it count.

A rating needs a finished run. There is nothing to rate before it ends.

### Rating a turn yourself

While you read a crew's conversation in the run drawer or on the run page, each finished turn has a thumbs up and a thumbs down under its reply, and **Add a note** to say why. Your rating is saved with your name and marked *a builder, in the editor* on the Feedback page, so it is never mistaken for a real user's. Changing your mind adds a new rating; the newest one counts. The conversations list counts each conversation's turns rated 👍 and 👎.

A thumbs down you give here does **not** add a test case. To keep a bad turn as a test, save it as one on purpose.

### Live quality watch

At the bottom of the Feedback page, *Live quality watch* grades a share of live runs automatically:

- *Grade this share of runs*: how many runs to score.
- *Alert when quality drops*: when to warn you.

Click **Save settings**. Warnings appear on the Dashboard.

## Suggested fixes

A suggested fix says "the instructions should have said this instead", about a step that went wrong. It changes text in a workflow's draft: an AI step's instructions, a crew member's instructions, or the crew lead's.

To make one, open the run, select the step, and click **Suggest a fix**. Describe *What went wrong in this run?* and save the suggestion.

The **Suggested fixes** page lists them under *Open*, *Applied* and *Dismissed*. Each one shows *Now says* next to *Suggested*.

- **Apply to draft** writes the change into the workflow's draft and does nothing else. It never publishes. The page says *Applied to the draft — publish the workflow to make it live.* The change reaches the live workflow only when someone publishes, through its [evaluations](evals.md). <!-- docs-lint: quote -->
- **Dismiss** drops it.

If someone edited the draft after the suggestion was made, the button becomes **Apply anyway**. Compare *Now says* with *Suggested* before you apply.

One case cannot be applied for you: when a crew's lead takes its instructions from a separate agent. Edits to an agent take effect at once, which would skip the evaluation check. Make that change on the agent's own page, then dismiss the suggestion.

## The Dashboard's totals

The Dashboard counts every run, including evaluation and test runs, so it answers "what ran", not "what ran for real customers". If you report on live use only, filter the runs yourself. The Dashboard is a summary, not an audit trail; for who changed what, see the audit log in [Members and access](../workspace/members-and-access.md).

## For developers

??? note "Sending ratings and reading these over the API"
    | Endpoint | Who calls it | For |
    |---|---|---|
    | `POST /v1/runs/{id}/feedback` | your app, with an API key | recording a rating (1 to 5) and comment on a finished run |
    | `GET /api/feedback` | the app | listing feedback |
    | `GET /api/insights/summary` | the app | the Dashboard's figures: spend, quality and activity |
    | `POST /api/change-proposals` | the app | raising a suggested fix from a run step |
    | `GET /api/change-proposals[/{id}]` | the app | listing and reading suggested fixes |
    | `POST /api/change-proposals/{id}/apply` | the app | writing one into the draft |
    | `POST /api/change-proposals/{id}/dismiss` | the app | dismissing one |

    The person a rating belongs to is taken from the run's conversation when the rating is saved, so erasing that person's data later also removes ratings left outside the conversation. See [End users and privacy](../../developer-guide/embed/end-users-and-privacy.md).

    A suggested fix saves the draft text as it was when the fix was made. That is what lets the app show before and after, and notice when the draft has changed since. Applying a fix whose lead takes its instructions from an agent returns `409`.

    See [API](../../developer-guide/connect/api.md) for keys and scopes.

## Next

- [Evaluations](evals.md) covers suites, checks and the publishing gate.
- [Watching your workflows run](watching-runs.md) shows where **Suggest a fix** and **Add to eval suite** are.
