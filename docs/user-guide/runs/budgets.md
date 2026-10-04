# Budgets

Set how much the workspace may spend on AI models each month, get a warning before it runs out, and decide what happens to calls Tamtree cannot price.

!!! info "Before you start"
    For admins who look after a workspace's spending. Setting a budget needs the admin [role](../../get-started/key-ideas.md#member-and-role). [Model prices](../models/model-prices.md) explains where the costs come from. Takes about 5 minutes.

## What it is

A [budget](../../get-started/key-ideas.md#budget) caps what the workspace spends on AI models this month. When spending reaches the cap, new runs pause until you raise the limit or the month starts again.

Open **Settings → Budgets**. The page shows *Spent this month* (tokens in, tokens out and spend) and a bar for how much of the budget is used.

```mermaid
flowchart LR
    A["0%"] --> W["Warn at 80%<br/>bar turns amber,<br/>nothing blocked"]
    W --> C["100%<br/>new runs paused"]
    C -- "raise the limit,<br/>or a new month" --> A
```

## Set a budget

Under *Monthly budget*, fill in:

| Setting | What it does |
|---|---|
| Monthly budget (USD) | The most the workspace may spend this month, such as `500`. |
| Warn at (% of budget) | When the bar turns amber and the page warns that the cut-off is coming. 80% unless you change it. Nothing is blocked at this point. |
| Unpriced calls allowed | How many model calls with no known price the month may make; see below. `0` turns this check off. |
| Enforce budget | When off, Tamtree tracks spending but never blocks runs. |

Click **Save budget**. Later, use **Edit budget** or **Clear budget**.

When spending passes the warning level, the page says how much is left before new runs pause. At the cap it says *You've reached your monthly budget — new runs are paused until you raise the limit or the month resets.* <!-- docs-lint: quote -->

## How exact the cap is

Tamtree checks the budget between steps. A single expensive step that starts just under the cap can take spending over it. Treat the cap as accurate to within one step.

## Calls Tamtree cannot price

When nothing can price a model call (see [Model prices](../models/model-prices.md)), that call adds nothing to the month's spend. The budget cannot see it, so to a budget an unpriced model is free to run.

*Unpriced calls allowed* limits that. Once the month's unpriced calls reach the number you set, new runs are refused with `unpriced_spend_blocked`, and the message says how many calls there were and what to do. It counts exactly the calls that **Settings → Model pricing** lists as unpriced, so the refusal and the page that fixes it always agree.

It starts at `0`, which means off. If it were on from the start, a workspace already using an unpriced model would find its runs blocked the morning after an upgrade, for something that worked the day before. Turning it on is a deliberate choice.

To clear a block:

- add the missing prices on **Settings → Model pricing**. A rate of `0` is allowed and means the model is genuinely free; or
- raise *Unpriced calls allowed*, which says "I know these calls are not measured, and I accept that".

Raising the *Monthly budget* does not clear it, because the money cap is not what ran out.

## Next

- [Model prices](../models/model-prices.md) explains exact and estimated costs, and how to add a price.
- [Watching your workflows run](watching-runs.md) shows the cost of each run.
