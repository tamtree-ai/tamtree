# API to knowledge

Calls an API, turns each record into a searchable document with a Code
step, and indexes the results into a knowledge base. Reach for this when
records need joining, filtering, or reshaping before they are worth
searching — a plain REST feed that needs no transforming is better served
by a declarative knowledge source, not a workflow.

## What's inside

- A knowledge base (`api-records`) the flow indexes into.
- One pipeline: manual trigger → HTTP request → Code (reshape) → knowledge
  upsert.

## Setup

The HTTP step points at a placeholder URL — repoint it at your API and
bind a credential from the inspector if it needs one (nothing secret ships
in the template). Needs a dedicated instance on hosted, because it
contains a Code step.
