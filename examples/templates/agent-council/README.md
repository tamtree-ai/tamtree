# Agent council

A policy-gated council workflow: a manual trigger takes an idea, a
Gatekeeper agent checks it against company policy, three council agents
weigh in from different angles (innovator, analyst, strategist), and a
Judge agent synthesizes one final, decisive version.

## What's inside

- A company policy resource the Gatekeeper checks against.
- Five agents: Gatekeeper, three council members (Alpha/Beta/Gamma), Judge.
- One pipeline flow wiring them together with a safety branch — ideas that
  fail the Gatekeeper's check route to a rejection step instead of the
  council.

## Setup

Agents install as drafts. Wire a model profile on each agent and publish
before running end to end. No credentials or external connections needed.
