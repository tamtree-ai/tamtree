---
name: refund-workflow
description: How to process customer refund requests end to end.
---

# Refund workflow

Process refunds within 30 days of purchase. Confirm the order id with the
customer first, then check the payment status before promising anything.

1. Look up the order with the `orders.lookup` tool.
2. If the order is older than 30 days, offer store credit instead.
3. For approved refunds, always summarize the amount and ETA back to the
   customer in plain language.

Never promise a refund timeline shorter than 5 business days.
