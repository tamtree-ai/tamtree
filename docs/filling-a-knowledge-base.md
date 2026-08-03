# Filling a knowledge base

A knowledge base holds the text your agents and workflows search. There are two
ways to get text into one, and the whole of this page is about which to reach
for.

| | **Built-in ingestion** | **A workflow** |
|---|---|---|
| Where you set it up | Knowledge → your base → *Add a document* | The flow editor |
| What it can read | Uploads, web pages, a whole site, a folder on the server, an API you describe | Anything a workflow can reach |
| What it can do to the text | Redact, summarize, run a script, scope a page with CSS selectors | Anything you can write |
| Keeping it fresh | Built in — pick a sync frequency and it re-reads what changed | Your trigger |
| Building required | None | A flow |

**Start with built-in ingestion.** It covers most of what people actually need,
including the parts that look like they would need a workflow: re-syncing on a
schedule, crawling a site, stripping a nav bar out of a page, condensing long
documents through a model, and removing personal data before anything is stored.
None of that needs a flow.

Reach for a workflow when the shaping is the hard part:

- The records need **joining** — one API for the tickets, another for the
  customers, and the useful document is both.
- They need **filtering or branching** — index the resolved ones, ignore the
  rest, route the escalations somewhere else as well.
- The source needs **custom auth or a handshake** no source config can express.
- Something else in the same run has to happen — post to Slack, open an issue,
  write a row — and the indexing is one step of it.

## The three knowledge steps

| Step | What it does |
|---|---|
| **Knowledge search** | Looks a question up and passes the matches on. |
| **Split text** | Breaks text into the pieces a knowledge base indexes. |
| **Index into knowledge** | Adds or updates documents in a knowledge base. |

**Split text is optional.** Leave it out and *Index into knowledge* splits the
text with the knowledge base's own settings, which is the right choice unless
you have a reason to differ. Put it in when you want to see, filter or enrich
the pieces before they are stored.

### Re-running is safe, and that is what `Document key` is for

*Index into knowledge* keys each document on the **Document key** you give it. A
second run with the same key **replaces** that document rather than adding a
copy — so a workflow on a schedule keeps the base the same size instead of
doubling it every night.

Use something stable from the source: a URL, a record id, a file path. Leave the
key empty and the text itself becomes the key, which still makes an unchanged
re-run a no-op — but editing the text then creates a *new* document and leaves
the old one behind. If you have an id, use it.

Unchanged content is not re-embedded at all: the step notices and skips, so a
nightly run over a slow-moving corpus costs nothing.

## A workflow never picks an embedding model or a vector store

Every knowledge step names a **knowledge base**, and nothing else. The base
carries both the embedding model and the store, so the model that wrote a vector
and the model that searches for it are always the same one. That is not a
convention you have to keep to — there is no step that could break it.

The cost is real and worth stating: an existing collection in some vector store
that is not modelled as a knowledge base is not reachable from the canvas. The
answer is to bring that data into a knowledge base — over a connection to that
same store, if it must live there — which gets you retrieval settings, agent
attachment, groundedness checking and the model/store pairing on the way.

## Using what you indexed

Nothing about a workflow-written document is special. It shows up in the
documents table with the run that wrote it, it is searched by the same settings
as everything else, and it is reachable three ways:

- **Attach the base to an agent** — Agents → your agent → Knowledge. The agent
  searches it when it needs to.
- **The Knowledge search step**, in this or any other workflow.
- **The playground** on the knowledge base's own page, for checking what a
  question actually returns.

The base's page also shows which workflows feed it, what their recent runs
wrote, and when it was last indexed.

## Two templates to start from

Both are in the template gallery, and both install their own knowledge base, so
they run in an empty workspace.

**Crawl a site into a knowledge base** — fetch a page, strip it to the text you
want with a Code step, split it, index it. Use it when a page needs cleaning up
that the built-in web-page source cannot express. If all you need is "index this
page and ignore the nav bar", the built-in source does that with a CSS selector
and no flow.

**Index an API into a knowledge base** — call an API, turn each record into a
document with a Code step, index them. Use it when the records need joining,
reshaping or filtering. A plain REST feed that needs none of that is a
*declarative source* — describe it once under Knowledge and it syncs itself.

!!! warning "Both templates contain a Code step"

    Code steps run on **dedicated instances only** on Tamtree Cloud; shared
    instances cannot run them, so neither template will run there. Built-in
    ingestion — sources plus sync — is the answer on a shared instance, and it
    is not a lesser one: it covers crawling, folders, APIs, redaction and
    summarizing without a flow at all. Self-hosted instances run Code steps
    normally.
