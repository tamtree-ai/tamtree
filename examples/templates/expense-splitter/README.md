# Expense splitter

Splits a shared expense evenly across a list of participants and stamps a
settlement note per person. Deterministic — a Code step does the
arithmetic, nothing reaches a model or the network.

## What's inside

- One pipeline: manual trigger → Set (capture the claim) → Code (split
  evenly, one output item per participant).

## Setup

Nothing to configure — install and press Run with a JSON payload like
`{"description": "Team dinner", "amount": 128.40, "participants": ["ada", "grace", "hedy"]}`.
Needs a dedicated instance on hosted, because it contains a Code step.
