# Model pricing

What it costs to run Tamtree is one question ([What it costs](../../self-hosting/size-and-cost/costs.md)); what
the *models* cost is another, and it is the one that grows with use. This page
is about the second: where Tamtree gets a price from, why a figure says
`~$0.12` on one screen and `$0.12` on another, and what to do when it says
nothing at all.

## Where a price comes from

Every model call Tamtree records lands in the usage ledger with the tokens it
spent and a note saying **how it was priced**. There are five answers, and they
are tried in this order:

| Source | What it means | Reported as |
|---|---|---|
| **Billed** | The provider told us what it charged for that call. | exact |
| **Yours** | A rate you entered in the price book. | exact |
| **Free** | A provider that never charges — the `fake` dev provider, or a local Ollama. | exact (zero) |
| **Public rate** | A public list price, from the catalog Tamtree ships. | estimated |
| **No price** | Nothing could price it. | *not counted* |

A billed figure wins because it is the only one that already includes caching,
BYOK and routing discounts. On one real workspace those made the true bill
about **1.8× cheaper** than the list rate, so an estimate is genuinely an
estimate, not a rounding difference.

The last row is the one to watch. A call nobody could price contributes
**nothing** to a total — not zero, *nothing* — because a zero would be
indistinguishable from a free model. Instead Tamtree counts those calls and
tells you: a spend figure reads "$12.40 · 6 calls could not be priced" rather
than quietly reporting $12.40 as the whole story.

## Closing a pricing gap

**Settings → Model pricing** lists every model this workspace ran that nothing
could price, with the call and token counts behind each one. Adding a rate
takes a provider, a model, and what it costs per 1,000 tokens in and out.

Two things to know before you do:

- A new rate prices **future** calls. It does not go back and re-price spend
  already recorded — the ledger is a record of what was charged, not a view
  over the current price book.
- Your own rate makes every figure that uses it **exact**. That is the point of
  entering one even for a model the public catalog already knows: your
  negotiated rate is not the list rate.

## The public catalog, and why it is pinned

Tamtree's catalog rates come from the price map bundled inside the LiteLLM
package it ships with. That map can also be fetched from the network the first
time it is loaded, and Tamtree deliberately **does not** do that: every worker
start would become a call to a third party, before it could run anything, for a
number that is an estimate in the first place. A slow or blocked fetch would
show up as slow workers, which is a bad trade for a rate card.

The cost of pinning is staleness — the map only moves when the package does,
and vendors reprice more often than that. So the freshness is bought back
explicitly, on a schedule you own:

```console
$ tamtree pricing refresh
14 model(s) considered; 3 added; 1 updated; 9 already current; 1 left alone (priced by an operator)
```

It looks at the models this deployment has **configured or actually called** —
not the thousands in the map — asks the catalog what each costs now, and writes
the answer into the price book as a *Public rate* row. Three things it will
never do:

- **Overwrite a rate you entered.** Rows marked *Yours* are left alone, always.
  That is the guarantee the whole command rests on.
- **Turn an estimate into an exact figure.** A refreshed row still prices as a
  public rate, so spend priced with it still reports as estimated. Landing in
  the price book changes how visible the number is, not how much it is trusted.
- **Price a free model.** A model the catalog quotes at zero is left to the
  *Free* rung, which is an exact zero rather than an estimated one.

Editing a *Public rate* row in the UI claims it: it becomes *Yours*, it starts
reporting as exact, and refreshes stop touching it.

A daily or weekly cron is enough. Nothing breaks if it never runs — you simply
keep the rates that shipped with your install.

```cron
# refresh the model price book every night at 03:20
20 3 * * *  tamtree pricing refresh
```

## Budgets

A workspace budget caps month-to-date spend and pauses new runs when the cap is
hit. Three things worth stating plainly:

- It is checked at the **step boundary**, so a single expensive step can
  overshoot. Read the cap as "± one step", not as a hard ceiling.
- **Spend that could not be priced sums to nothing**, so the cap cannot see it:
  a model with no price is, to a budget, free to run. This is why the unpriced
  count matters operationally and not just cosmetically — and it is what the
  unpriced allowance below exists to bound.
- A budget **warns before it stops**. `Warn at (% of budget)` on the Budgets
  page, 80% by default, is where the meter turns amber and the page tells you
  the cut-off is coming. Nothing is blocked at the warn tier.

### The unpriced allowance

`Unpriced calls allowed` on the Budgets page is the answer to the second bullet.
Once the month's unpriced calls reach it, new runs are refused with
`unpriced_spend_blocked` and the message says how many and what to do. It counts
exactly the calls `/settings/pricing` lists as unpriced, so the refusal and the
screen that fixes it can never disagree.

**It ships at 0, which means off.** The gate is retroactive: a workspace quietly
running an unpriced model would otherwise find its runs blocked the morning
after an upgrade, for something that was fine the day before. Raising it is a
deliberate act, and there are two ways to clear a block:

- add the missing price rows (the `/settings/pricing` screen lists precisely
  which models are unpriced, and a `0` rate is a legitimate row — it means
  "genuinely free", and reports as exact rather than as unknown); or
- raise the allowance, which is the honest way to say "I know these calls are
  unmeasured and I accept it".

Raising the *spend* cap does not clear it. That is the point: the cap is not
what ran out.

## Why a total can look larger than the runs under it

Home totals include spend with no run attached — knowledge-base indexing,
authoring in the Composer, generated code and skills. That spend is real and it
is yours, so it counts; it just has no run to sit under. A workspace total is
therefore legitimately larger than the sum of its runs' costs.
