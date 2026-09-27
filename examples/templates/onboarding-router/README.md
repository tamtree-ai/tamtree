# Onboarding router

Routes a new hire's onboarding checklist to the right department queue —
engineering, sales, or general — based on their declared team.
Deterministic: no model, no credentials.

## What's inside

- One pipeline: manual trigger → Set (capture) → Switch (route by team) →
  one terminal Set per department with its own checklist note.

## Setup

Nothing to configure — install and press Run. Edit the checklist text in
each terminal step to match your own onboarding process.
