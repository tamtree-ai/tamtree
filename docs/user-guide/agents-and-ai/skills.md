# Skills

A **skill** is written know-how an agent follows — a refund policy, a house
style, a triage checklist. You write it once and attach it to any agent that
needs it, instead of pasting the same three paragraphs into five sets of
instructions.

On disk and over the API a skill is a `SKILL.md` document: a short frontmatter
block naming it and saying *when* to use it, then a markdown body of
instructions.

```markdown
---
name: refund-policy
description: Use when a customer asks for a refund or a return on an EU order.
---

# Refunds

Check the delivery date first — the 14-day window runs from delivery, not from
the order being placed.

- Inside the window, refund in full and don't ask the customer to justify it.
- Outside it, offer store credit and say plainly that the window has passed.
```

The `description` is the load-bearing field. It is how an agent decides whether
to reach for this skill at all, so write a sentence or two about the situation,
not a title. A one-word description gets flagged for exactly this reason.

## Versions, and what an agent is actually running

Every save publishes a new, immutable version. Attaching a skill to an agent
**pins the version you attached** — editing the skill afterwards changes
nothing about a live agent until someone re-attaches it. That is deliberate:
fixing a typo in a skill should never quietly change what five agents do in
production.

The skill page's version history lists every version with its safety verdict,
and restoring one publishes it forward as a new version rather than rewriting
history.

## The lifecycle

Nothing reaches an agent without passing the safety check first.

```mermaid
flowchart LR
    A[Draft<br/>written, generated or imported] --> B{Safety check}
    B -->|nothing blocking| C[Checked<br/>agents can attach it]
    B -->|something blocking| D[Quarantined<br/>no agent can attach it]
    D -->|edit the content and save| B
    C --> E[Attached to an agent<br/>at that exact version]
```

A skill sits in **Checking…** for a moment after every save while the scan
runs — usually under a minute. It then reads **Checked** or **Quarantined**.

**Quarantine is fail-closed and there is no override.** There is no button, no
admin setting and no API call that attaches a quarantined skill; the agent API
returns a 409 if you ask it to, and the runtime refuses the content besides.
The only way out is the way through: edit the content so the finding is no
longer true, and save to re-check. The report says so where you'd look for an
override.

## What the safety check looks for

Anything an agent reads can end up in a model provider's logs, and anything
that arrived from outside your workspace is text somebody else wrote. The scan
covers both risks:

- **Leaked credentials** — API keys, tokens, private key blocks, and
  password-shaped assignments (`api_key = <40 random characters>`). These
  block.
- **Hidden instructions** — text that tries to override your agents' own
  instructions, the classic prompt-injection shape. A strong match blocks; a
  weak one is raised as an advisory.
- **Size** — a skill has to fit in the prompt alongside everything else. Past
  64 KB blocks; past half of it is a nudge to split the skill up.
- **A weak description** — advisory. An agent with nothing to go on picks the
  skill at the wrong moments, or never.
- **Outside links** — informational only. Tamtree never fetches a link for an
  agent; the finding is there so the links aren't a surprise.

Findings come in three severities, and **only `block` quarantines anything**.
A skill can read *Use with care* — passed, attachable, with something worth a
look — and that is a complete, normal state, not a soft failure.

## Where skills come from

Five ways in, one funnel. Everything below is parsed, scanned and quarantined
by exactly the same code path; nothing is trusted because of where it came
from, and the skill page records which route each skill took.

| Route | What it is |
| --- | --- |
| **Write it here** | Start from a blank page: a name, a description, and the instructions in the editor. |
| **✨ Describe it** | Say what the skill should teach in a line or two and a model writes the first draft. Nothing is stored until you press **Save & re-check** — the draft is text in your browser, not a skill. |
| **From Git** | Import every `SKILL.md` in a repository (or every flat `.md`, for a `tamtree pull` export tree). `https://` URLs only; private repositories authenticate with a [stored credential](#importing-from-a-private-repository). |
| **Upload or paste** | A `.md` file off your disk, or text pasted from wherever you found it. Files import one at a time, so one bad file doesn't stop the rest. |
| **A template package** | Skills that ship inside an installed template. |

There is no marketplace tab, on purpose. The listings on the skill-aggregator
sites resolve to GitHub repositories, which the Git tab already imports — a
first-class registry would put an unvetted namespace inside the trust path
without adding a capability.

Two rules hold across all of them:

- **Everything imported is quarantined until it has been scanned.** An import
  cannot land content in front of an agent; only a clean scan can.
- **Tamtree never fetches remote content while a skill runs.** A skill is text
  that was scanned at import time. If it names a URL, the agent reads the URL
  as words — nothing goes and gets it.

## Importing from a private repository

Pick a **credential** on the Git tab and the import authenticates with it. The
credential is an ordinary Basic auth credential from the credential store — git
over `https://` *is* HTTP basic auth, so a GitHub or GitLab personal access
token goes in the **password** field and the username is whatever the host
ignores. Only Basic auth credentials are offered; an OAuth one would hand you a
401 from the remote as its explanation.

**Do not put the token in the URL.** `https://ghp_xxx@github.com/acme/private.git`
is refused, with a pointer to the picker directly below it. That URL form fails
three ways at once: the token lands in git's command line, where `ps` is
readable by every other process on the machine; the URL is stored redacted, so
every later check runs anonymously; and nothing tells you either happened. The
credential travels to git through the environment instead, and appears in no
command line and no log.

A few consequences worth knowing before you rely on it:

- **The binding outlives the import.** Update checks and update fetches
  re-resolve the same credential, so a private repository keeps working rather
  than importing once and failing forever.
- **Rotating the credential is enough.** Update the secret in the credential
  store and the next check uses it — nothing to re-import.
- **Deleting it is refused while skills use it.** The error names them (and the
  MCP servers, if any). Rotate instead of deleting; if you force the delete
  anyway, those skills fail their next check with a message saying the
  credential is gone and asking for a re-import.
- **One import, one binding.** Thirty skills out of one repository all share the
  credential that imported them.
- **The name is visible, the secret never is.** The skill page's provenance
  panel names the bound credential, the same way the picker does. Nothing shows
  the secret, not even masked.

Two limits are deliberate. Only `https://` remotes are supported — no SSH keys,
no GitHub App flow. And a stored credential is only ever sent to an allowlisted
host: **github.com, gitlab.com and bitbucket.org** unless your operator sets
[`TAMTREE_SKILL_CREDENTIAL_HOSTS`](../../reference/env-vars.md). Without that list,
anyone who can import a skill could read any Basic auth secret in the workspace
by pointing an import at a host they control — which is exactly what a
write-only credential store exists to prevent.

Skills imported from a private repository *before* this existed have no
credential recorded, and there is no way to attach one after the fact: **import
the repository again** with a credential selected. The re-import goes through
the normal review-and-scan path and supersedes nothing you have not approved.

## Update alerts for imported skills

A skill imported from Git remembers the repository, the branch or tag, the
folder, and the commit it came from. Tamtree checks whether that repository has
moved — once per skill per day at most, on a page load, one `git ls-remote`
with no clone — and shows an **Update available** chip when it has.

That check is **repo-level**: a moved `HEAD` means the *repository* changed,
not necessarily this skill's file. The file-level answer costs a full clone, so
it happens when you ask for it. **Review update** shows the actual diff between
your copy and the repository's, and importing it publishes a new version that
goes through the scan again — upstream content is untrusted every time it
arrives, so an update *can* be quarantined. That's the feature working. Your
agents keep the version they pinned until you attach the new one, so a bad
update costs you a review, not an outage.

When the repository moved but this skill's file didn't, the review says so and
offers **Mark as up to date**, which clears the alert without creating a
version.

Skills imported before update tracking existed have no recorded commit; their
provenance panel says so, and re-importing once enables alerts.

## Plugging your own generator in

**✨ Describe it** calls one model by default, using the workspace's default
model profile. You can replace that with a whole workflow of your own — a
"skill generator council" that drafts, critiques and rewrites before answering
— without touching Tamtree's code.

Set `TAMTREE_SKILL_GENERATOR_FLOW_ID` to the id of a **published pipeline flow
in the same workspace**. The contract:

- The flow is started with input `prompt` — the text the user typed.
- It must produce an output named `skill_markdown` containing a valid
  `SKILL.md`, i.e. one that parses and passes the size limit.
- It must finish within **120 seconds**; the request fails if it doesn't.

Everything after that is unchanged: the draft appears in the same review step,
and it becomes a skill only when the user saves it, through the same scan. A
generated skill has no privileges an unscanned pasted one lacks.

If the id names a flow that doesn't exist, isn't a pipeline, or has never been
published, generation **fails with that reason** — it never falls back to the
built-in generator. A seam that quietly does something else is a seam nobody
can debug.

!!! note

    Refining a draft ("Refine with AI") always uses the built-in path. A
    council for revision is a larger idea, and one environment variable meaning
    two different things would be worse than no seam at all.
