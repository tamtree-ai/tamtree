# Crawl to knowledge

Fetches a page, strips it down to the text worth keeping with a Code step,
splits it, and indexes it into a knowledge base. Reach for this when a
page needs cleaning up that built-in ingestion cannot express.

## What's inside

- A knowledge base (`crawled-pages`) the flow indexes into.
- One pipeline: manual trigger → HTTP request → Code (clean/split) →
  knowledge upsert.

## Setup

The HTTP step points at a placeholder URL — repoint it at the page you
want to crawl. Needs a dedicated instance on hosted, because it contains a
Code step.
