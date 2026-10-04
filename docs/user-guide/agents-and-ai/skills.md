# Skills

Write know-how once, such as a refund policy or a house style, and give it to every agent that needs it.

!!! info "Before you start"
    For people who set up agents. You should know what an [agent](../../get-started/key-ideas.md#agent) is. Takes about 15 minutes.

## What it is

A [skill](../../get-started/key-ideas.md#skill) is a set of written instructions an agent follows, such as a refund policy, a house style or a checklist for sorting support tickets. You write it once and attach it to any agent that needs it, instead of pasting the same paragraphs into the instructions of five agents.

A skill is a short document in Markdown, saved as `SKILL.md`. It starts with a name and a description of when to use it, followed by the instructions:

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

The description matters most. An agent reads it to decide whether to use the skill at all, so write a sentence or two about the situation in which it applies, not a title. Tamtree flags a one-word description for this reason.

## How a skill gets to an agent

Every skill passes a safety check before any agent can use it.

```mermaid
flowchart LR
    A["Draft<br/>written, generated or imported"] --> B{"Safety check"}
    B -- "nothing blocking" --> C["Checked<br/>agents can use it"]
    B -- "something blocking" --> D["Quarantined<br/>no agent can use it"]
    D -- "edit and save" --> B
    C --> E["Attached to an agent<br/>at that exact version"]
```

After every save, a skill shows **Checking…** for a moment while the check runs, usually less than a minute. It then shows **Checked** or **Quarantined**.

A quarantined skill cannot be attached to any agent. There is no button, setting or API call that overrides this. The only way out is to edit the skill so the problem is gone, then save it to check again. The check's report says so where you might look for an override.

A skill can also show *Use with care*: it passed and you can attach it, but the check found something worth a look. That is a normal, finished state.

## What the safety check looks for

Anything an agent reads can end up in an AI provider's logs, and anything from outside your workspace was written by somebody else. The check looks for both risks.

| Finding | Effect |
|---|---|
| Leaked secrets: API keys, tokens, private keys, or a password written into the text | Blocks |
| Hidden instructions that try to override your agents' own instructions (prompt injection) | Blocks when the match is strong; a warning when it is weak |
| Size over 64 KB, because a skill has to fit in the prompt with everything else | Blocks; over 32 KB is a suggestion to split it |
| A weak description, so an agent cannot tell when to use it | Warning |
| Links to outside pages | For information only. Tamtree never opens a link for an agent; the finding is there so the links are not a surprise. |

Only a finding that blocks quarantines a skill.

## Versions

Every save creates a new version, and old versions never change. Attaching a skill to an agent fixes the version you attached. If you edit the skill afterwards, agents already using it keep the old version until someone attaches the new one. Fixing a typo in a skill can never quietly change what five agents do.

The skill's version history lists every version with its safety result. Restoring an old version saves it as a new version; nothing in the history is rewritten.

## Add a skill

Open **Skills**. There are five ways to add a skill. All of them go through the same check, and the skill's page shows where it came from under *Where it came from*.

| Way in | How |
|---|---|
| Write it | Click **New skill**. Fill in *Name* (such as `refund-policy`), *When should agents use this?* (the description) and *Instructions*, then click to create it. Creating it saves version 1 and starts the safety check. |
| Describe it | On **New skill**, use *Start from a description*: answer *What should this skill teach your agents?*, pick a model, and an AI model writes a first draft into the form. Nothing is saved until you create the skill; until then the draft is only text in your browser. |
| From Git | Click **Import**, then the **From Git** tab. Enter the *Repository URL* (an `https://` address), and optionally a *Branch or tag* and a *Folder*, then click **Import from Git**. It imports every `SKILL.md`, or, for a folder exported with `tamtree pull`, every `.md` file. A private repository needs a *Credential*; see below. |
| Upload or paste | Click **Import**, then **Upload files** for `.md` files from your computer, or **Paste** for text. Files are imported one at a time, so one bad file does not stop the rest. |
| A template | Skills that come inside a [template](../../get-started/key-ideas.md#template) you install. |

Two rules hold for every way in:

- Everything you import stays quarantined until it has been checked. An import cannot put anything in front of an agent; only a clean check can.
- Tamtree never fetches anything from the internet while a skill is in use. A skill is text that was checked when it was added. If it mentions a web address, the agent reads the address as words; nothing goes to fetch it.

There is no skills marketplace in Tamtree. Skills listed on public skill sites live in GitHub repositories, which **From Git** already imports.

## Import from a private repository

1. Save the access token as a [credential](../../get-started/key-ideas.md#credential) of the Basic auth kind. Put a GitHub or GitLab personal access token in the **password** field; the username can be anything, because the host ignores it.
2. In **Import** → **From Git**, enter the repository's `https://` address and pick that credential under *Credential* (the default is *None — public repository*). Only Basic auth credentials appear in the list; any other kind would just be refused by the host. <!-- docs-lint: quote -->

Do not put the token in the address, as in `https://ghp_xxx@github.com/acme/private.git`. Tamtree refuses that form and points you to the credential picker. An address with a token in it would expose the token to other programs on the server, would be stored with the token removed so later checks fail, and nothing would tell you either had happened.

Good to know:

- The credential stays linked to the skills it imported, so later update checks keep working.
- To change the token, update the credential. The next check uses the new one; you do not need to import again.
- Tamtree refuses to delete a credential while skills use it, and names those skills (and any MCP servers that use it). Change the token instead. If you delete it anyway, those skills fail their next check and ask you to import again.
- All the skills imported in one go share the credential that imported them.
- The skill's page shows the credential's name, never its secret.

Only `https://` addresses work, not SSH. A credential is only ever sent to github.com, gitlab.com or bitbucket.org, unless your operator adds other hosts with [`TAMTREE_SKILL_CREDENTIAL_HOSTS`](../../reference/env-vars.md). Without that limit, anyone who can import a skill could point an import at a server they control and collect the secret.

Skills imported from a private repository before credentials were supported have no credential linked, and you cannot add one afterwards. Import the repository again with a credential picked. The new import goes through the normal review and check.

## Updates to imported skills

A skill imported from Git remembers its repository, branch or tag, folder, and the exact commit it came from. When you open its page, Tamtree checks whether the repository has changed, at most once a day per skill, and shows **Update available** if it has.

That check only knows the repository changed, not whether this skill's file did. Click **Review update** to see the actual differences between your copy and the repository's. Importing the update creates a new version, which goes through the safety check again and can be quarantined. Your agents keep the version they have until you attach the new one, so a bad update costs you a review, not an outage.

If the repository changed but this skill's file did not, the review says so and offers **Mark as up to date**, which clears the alert without creating a version.

Skills imported before update checks existed have no recorded commit. Their page says so; import them again once to turn alerts on.

## For operators: use your own skill writer

??? note "Replace the model behind Start from a description with a workflow"
    By default, *Start from a description* asks one model, using the workspace's default model profile. You can replace it with a workflow of your own, for example one that drafts, reviews and rewrites before it answers.

    Set `TAMTREE_SKILL_GENERATOR_FLOW_ID` to the id of a published pipeline in the same workspace. That workflow:

    - receives the text the user typed as the input `prompt`;
    - must produce an output named `skill_markdown` holding a valid `SKILL.md` that is within the size limit;
    - must finish within 120 seconds, or the request fails.

    Everything else stays the same. The draft appears for review, and only becomes a skill when the user saves it, through the same check. If the id points at a workflow that does not exist, is not a pipeline or was never published, generation fails with that reason. It never falls back to the built-in writer.

    **Refine with AI**, which revises a draft, always uses the built-in writer.

## Next

- [Agents](agents.md) shows how to attach a skill to an agent.
- [Knowledge bases](knowledge-bases.md) covers documents your agents can search.
