# Daily Tech News Digest

A Tamtree workflow template: every day, read [The Verge](https://www.theverge.com/)
and [TechCrunch](https://techcrunch.com/), pick the most interesting AI / Space /
IT-industry stories, and email a short, artistic digest — full links included —
to a list of recipients, sent by an agent over a **Resend MCP** tool.

The pipeline does no parsing at all. It fetches the two feeds, merges them, and
hands them over untouched. Reading the feeds, deciding which stories are
interesting, writing the summaries, composing the email and sending it are all
one agent's job — this is an agentic workflow, not a scraper with a language
model bolted on the end.

## What's in this package

| File | Resource |
|---|---|
| `template.yaml` | The installable manifest, and the slots the importer binds |
| `flows/tech-news-digest.yaml` | The pipeline: Schedule Trigger → fetch both feeds → merge → collect → set recipients → call the crew |
| `flows/digest-composer-crew.yaml` | A one-agent crew that runs the curation + send step |
| `agents/digest-composer.yaml` | The agent that reads the raw articles, curates, writes, and sends the email |

## Install

This package is also checked into the product repo's gallery at
`examples/templates/tech-news-digest`, which is where the **Templates page**
reads from (`gallery_dir()`). Copied there, it appears in the catalog on the
next page refresh — the listing globs the directory per request, so no restart.

A gallery template that fails manifest validation is **skipped silently** —
`list_gallery` and `_gallery_packages` both swallow the error so one broken
example can't take the page down. So a template that doesn't appear is usually
an invalid `template.yaml`, not a missing one.

Otherwise, zip the package and import it (Templates → Import), or install from
disk:

```sh
zip -r ../tech-news-digest-template.zip .          # template.yaml must be at the zip root
tamtree template install ./tech-news-digest --workspace <ws> --model primary=<model-profile-id>
```

Everything installs as **drafts**, so nothing runs until you finish the setup
below and publish.

## Setup

### 1. Register a Resend MCP server (before installing)

Settings → MCP servers → add server, with your own Resend API key
(`https://mcp.resend.com/mcp`, bearer auth). This is deliberately *not* part of
the package: MCP servers are registered per workspace with your own credentials
and never ship inside a template.

The manifest declares this as an `mcp` slot expecting a tool named
**`send-email`** — hyphenated, which is what the official Resend server
registers ([`src/tools/emails.ts`](https://github.com/resend/resend-mcp/blob/main/src/tools/emails.ts),
alongside `send-batch-emails`, `list-emails`, `cancel-email` and friends). The
catalog holds the template at *needs setup* until a healthy server in your
workspace exposes a tool by that exact name. If you point the slot at some
other mail server that spells it differently, edit
`spec.requires.mcp[0].tools` in `template.yaml` to match.

### 2. Bind a model at install

The install screen asks for the `primary` slot: pick a **tool-capable chat**
model. The agent has to be able to call a tool — it sends the mail itself.

### 3. Attach the tool to the agent (after installing)

Agents → `digest-composer` → Tools → add your Resend server's send-email tool.

This step can't be done by the package: tools are environment-bound, so the
installer drops any tool a package names and expects you to reconnect the
equivalent. A `tools:` list in the agent YAML would be silently ignored, so this
package doesn't pretend to carry one.

While you're there, mark that tool **allowed to run autonomously**. MCP tools
are treated as side-effecting, so without it the daily run parks on a human
approval that nobody is awake to give. Leave it off if you'd rather review every
send by hand for the first few days.

### 4. Set the recipients

Open the `tech-news-digest` flow → the **config** node (a Set Fields step right
before the send step) → replace `you@example.com` with your real list. It sits
right before the send step so re-running the fetch steps above can never lose it.

### 5. Publish, then enable

Publish `digest-composer`, then `digest-composer-crew`, then `tech-news-digest`
(the agent and the crew have to exist before the flow that calls them). Then
enable the trigger on `tech-news-digest`.

## Frequency

The Schedule Trigger's `cron` param, five fields
(`minute hour day-of-month month day-of-week`), plus an IANA `timezone`:

| Cron | Runs |
|---|---|
| `0 8 * * *` | daily at 08:00 (the default) |
| `0 8 * * 1-5` | weekdays only |
| `0 8 * * 1` | Mondays only |
| `0 8,18 * * *` | twice a day |

`overlap: skip` means a run that is somehow still going when the next one is due
just skips that fire rather than stacking up.

## Why a crew, not a simpler pipeline step

Tamtree's single-call agent node (`tamtree.agent_step`) refuses to run
side-effecting tools — sending mail included. Only a crew (`tamtree.agent` as a
lead, run here through a `tamtree.crew` step) can. That's also what makes the
"artistic email" real: the agent sees the *raw* article list and does the
curating, writing, and sending in one reasoning pass, rather than a
deterministic step handing it pre-picked, pre-summarized content to forward.

## Customizing

- **Sources.** A third feed is one `tamtree.http_request` node plus a second
  `tamtree.merge` to fold it in (merge takes two branches at a time). Nothing
  else changes — there is no parser to teach, and the agent's instructions
  already tell it not to assume every feed is the same format.
- **How many stories, the tone, how far back to look.** All of it lives in
  `digest-composer`'s `instructions`, because all of it is the agent's
  judgement. Edit the "pick the 4-6 most interesting" line to change the count.

## What the agent is actually up against

The two sources do not speak the same dialect. TechCrunch publishes **RSS 2.0**
(`<item>`, the URL as `<link>` text, RFC-822 dates); The Verge publishes **Atom**
(`<entry>`, the URL in a `<link href=…>` *attribute*, ISO-8601 dates, everything
namespaced). Anything that assumes one shape gets nothing at all from the other
— and gets it silently, as a digest that merely looks TechCrunch-heavy.

So the agent's instructions name both dialects explicitly and tell it that a
source yielding zero stories means it misread the format, not that the site had
a quiet day. That check is worth keeping if you edit the instructions.

Two feeds are roughly **50 KB of markup, ~13k tokens**, per run. Well within a
modern context window, but it is the real cost of doing it this way, and it
scales with each source you add. The other cost is that link accuracy is now the
model's job — hence the instruction to copy every URL exactly and never
reconstruct one from a headline.

## Verified, and not yet verified

Checked against the product contracts (`~/sites/tamtree`), all green: manifest
and resource parse, the package secret scan, the external-slot lint,
`validate_flow` on both flows against the live node registry, and a zip
round-trip through `parse_package_zip` — the same path a Templates → Import
takes.

Still unproven, because it needs a running stack and a real Resend server:

1. `tamtree template install ./tech-news-digest --workspace <ws> --model
   primary=<model-profile-id>` — that the model slot binds and the three
   resources land as drafts.
2. A real run — that the crew step passes `feeds` and `recipients` through to
   the agent, and that the send-email call is not parked on an approval gate.
3. That your Resend server reports its tool as `send-email`, matching
   `spec.requires.mcp[0].tools`. If it doesn't, the catalog holds this template
   at *needs setup* indefinitely.
