---
name: expense-policy
description: The bands, thresholds and hand-offs the expense desk applies to a claim.
---

# Expense policy

Bands are decided by amount alone. Thresholds are **exclusive** — a claim of
exactly 50 is *not* auto-approved, and exactly 500 *is* escalated.

| Amount | Band | Decision | Queue |
|---|---|---|---|
| `< 50` | `auto` | `auto_approve` | `payouts` |
| `< 500` | `review` | `needs_review` | `finance-review` |
| `>= 500` | `escalate` | `escalate` | `controller` |

When answering a question about a claim:

1. State the band and the exact threshold that put it there.
2. Name the queue it routes to and who acts next.
3. If the amount is missing, ask for it — never guess a band.
4. Ground any rule you cite in the `expense-handbook` knowledge base rather
   than restating it from memory.
