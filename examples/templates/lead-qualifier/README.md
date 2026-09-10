# Lead qualifier

Scores an inbound lead against a simple policy — declared budget — and
routes it to a hot, warm, or cold queue. Deterministic: no model, no
credentials, nothing that reaches the network.

## What's inside

- One pipeline: manual trigger → Set (score + band) → Switch (route) →
  one terminal Set per band.

## Setup

Nothing to configure — install and press Run. Edit the budget thresholds
in the `score` step to match your own qualification policy.
