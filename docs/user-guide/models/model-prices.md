# Model prices

Understand where the costs Tamtree shows for AI models come from, why some say `~$0.12` and others `$0.12`, and what to do when a model has no price.

!!! info "Before you start"
    For people who watch what a workspace spends on AI. Adding a rate needs the admin [role](../../get-started/key-ideas.md#member-and-role). Takes about 10 minutes.

## What it is

What it costs to run Tamtree's servers is one question, answered in [What it costs](../../self-hosting/size-and-cost/costs.md). What the AI models cost is another, and it is the one that grows as you use Tamtree more. This page is about the models.

Tamtree records every model call, with the tokens it used and how it was priced. Tamtree tries five ways to price a call, in this order:

| Source | What it means | Shown as |
|---|---|---|
| Billed | The provider said what it charged for that call. | exact |
| Yours | A rate you entered in the price book. | exact |
| Free | A provider that never charges, such as a local Ollama, or the `fake` provider used in development. | exact (zero) |
| Public rate | A published list price, from the catalog that comes with Tamtree. | estimated, with `~` in front |
| No price | Nothing could price it. | not counted |

```mermaid
flowchart TB
    C["A model call"] --> B{"Did the provider<br/>say what it charged?"}
    B -- "yes" --> E1["Billed: exact"]
    B -- "no" --> Y{"Is there a rate<br/>you entered?"}
    Y -- "yes" --> E2["Yours: exact"]
    Y -- "no" --> F{"Free provider?"}
    F -- "yes" --> E3["Free: exact zero"]
    F -- "no" --> P{"In the public<br/>catalog?"}
    P -- "yes" --> E4["Public rate: ~estimate"]
    P -- "no" --> N["No price: not counted"]
```

A billed figure comes first because it is the only one that already includes discounts for caching, your own keys and routing. On one real workspace those discounts made the true bill about 1.8 times lower than the list price, so an estimate can be far off.

Watch the last row. A call that nothing could price adds nothing to a total. It is not counted as zero, because a zero would look the same as a free model. Instead, Tamtree counts those calls and says so next to the total, such as "$12.40 · 6 calls could not be priced", so you know $12.40 is not the whole bill.

## Add a missing price

Open **Settings → Model pricing**. *Models with no price* lists every model this workspace used that nothing could price, with the number of calls and tokens for each. When there are none it says *Everything this workspace ran has a price.*

To add a rate, go to *Add a rate*, fill in *Provider*, *Model*, *Input / 1K* and *Output / 1K* (the cost per 1,000 tokens in and out), and click **Add rate**. The *Price book* below lists every rate, marked *Public rate* or *Yours*.

Before you do:

- A new rate prices future calls only. Spend already recorded keeps the price it had, because the record shows what was charged at the time.
- A rate you enter makes every figure that uses it exact. Enter one even for a model the public catalog knows, if your agreed price differs from the list price.
- A rate of `0` is allowed. It means the model is genuinely free, and shows as an exact zero instead of as unknown.

## Budgets and unpriced calls

A [budget](../runs/budgets.md) cannot see spend that nothing could price, so to a budget an unpriced model costs nothing. The Budgets page's *Unpriced calls allowed* setting limits how many such calls a month may make. [Budgets](../runs/budgets.md) explains it.

## Why a total can be larger than its runs

Totals on the Home page include spend that belongs to no run, such as indexing a knowledge base, building with the Composer, and generating code or skills. That spend is real and it is yours, so it counts. A workspace total can therefore be more than the costs of its runs added together.

## For operators: keeping public rates current

??? note "Refresh the public price catalog"
    Tamtree's public rates come from the price list inside the LiteLLM package it ships with. LiteLLM can also download a newer list the first time it loads, but Tamtree turns that off on purpose: every worker start would then depend on a call to an outside service, for a number that is only an estimate, and a slow download would make workers slow to start.

    The cost is that the bundled list only changes when Tamtree is upgraded, and providers change prices more often. To catch up on a schedule you control, run:

    ```console
    $ tamtree pricing refresh
    14 model(s) considered; 3 added; 1 updated; 9 already current; 1 left alone (priced by an operator)
    ```

    It looks only at the models this install has set up or actually called, asks the catalog for each one's current price, and saves it in the price book as a *Public rate*. It never:

    - overwrites a rate someone entered (*Yours*);
    - turns an estimate into an exact figure: a refreshed rate still shows as estimated;
    - prices a model the catalog lists at zero; that stays *Free*, an exact zero.

    Editing a *Public rate* in the app makes it *Yours*: it then shows as exact, and refreshes leave it alone.

    Running it daily or weekly is enough. If it never runs, you keep the rates your install shipped with.

    ```cron
    # refresh the model price book every night at 03:20
    20 3 * * *  tamtree pricing refresh
    ```

## Next

- [Budgets](../runs/budgets.md) caps what a workspace spends each month.
- [Adding and using a model](add-a-model.md) covers model profiles.
