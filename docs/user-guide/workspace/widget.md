# Chat widget

Put a chat window on any website, answered by one of your crews: a support assistant on your marketing site, or an internal helper in a wiki.

!!! info "Before you start"
    For people who want visitors to chat with a crew. You need a [crew](../../get-started/key-ideas.md#crew) workflow, and someone who can paste a snippet into the website. The developer side of embedding is in [Embedding the widget](../../developer-guide/embed/widget-embed.md). Takes about 10 minutes.

## What it is

A [widget](../../get-started/key-ideas.md#widget) is a chat window you add to a website with a short snippet. Visitors type in it, and a crew answers. Its look and settings are kept in Tamtree, so when you change them, every site with the snippet picks up the change without pasting it again.

```mermaid
flowchart LR
    V["Visitor on<br/>your website"] -- "message" --> W["Widget"]
    W --> T["Tamtree"] --> C["Your crew"]
    C -- "reply" --> W
```

The app lists widgets on the **Widgets** page.

## Create a widget

1. Open **Widgets** and click **New widget**. If you have no crew yet, the page says *You need a crew workflow first*.
2. Under *Identity*, give it a *Name*, such as *Support chat*, and pick the *Crew workflow* that answers. You cannot change the crew later.
3. Under *Appearance*, choose:
    - *Display mode*: *Bubble*, *Window*, *Fullscreen* or *Inline*;
    - *Accent colour*, *Header title*, *Greeting*, and the *Composer placeholder* (the hint in the message box);
    - *Transparency*: *Minimal* or *Grounded* (see below).
4. Under *Access*, list the *Allowed origins*: the websites that may show the widget, one per line, such as `https://example.com`. Leave it empty, or use `*`, to allow any site. Hosted Tamtree does not accept `*`. Turn *Answer visitors* on.
5. Optionally, under *Advanced settings*, set the *Rate limit (messages per visitor, per minute)*.
6. Click **Create widget**.

The *Preview* on the right shows how it will look as you change the form.

## Add it to your website

After you create the widget, the *Embed snippet* box shows the code to paste, in three forms: *Script*, *React* and *iframe*. Click **Copy** and give it to whoever edits the website.

Prefer the *iframe* form where it fits your page. It keeps the widget separate from the rest of your site, which is safer. If you use it, add your Tamtree address to *Allowed origins* as well. [Embedding the widget](../../developer-guide/embed/widget-embed.md) explains the differences.

To change the widget later, open it, edit the form and click **Save changes**. The page says: *Changes here go live wherever the snippet is already pasted.* To remove it, use **…** → **Delete**.

## How much visitors see: Transparency

*Transparency* sets how much of the crew's work a visitor sees while it is answering. Nothing else changes.

- *Minimal* (the default) shows replies only, with a typing indicator while the crew thinks, uses tools and reads results.
- *Grounded* shows a one-line status that follows what the crew is doing, such as "Using knowledge_search…". If a [trust rule](../agents-and-ai/personas-and-policies.md) took a reply back and rewrote it, the visitor sees a short note, *This answer was reviewed and corrected*, instead of the text changing without explanation. There is no log or history, only what is happening at that moment.

Choose *Grounded* when visitors benefit from knowing the crew is doing real work, such as looking something up or a task with several steps. Choose *Minimal* when the crew answers quickly enough that showing its steps would only add noise.

*Transparency* never changes what a visitor may do; see the next section.

## When the crew needs a person

A crew can pause in two ways, and they are meant for different people.

The crew can ask the visitor something, such as "Is this for general reference, or your own situation?" The question appears as a normal message, sometimes with buttons to tap. The visitor can always type their own answer instead.

The crew can also wait for your team to approve something risky, such as a refund. The visitor only sees *Checking with our team before going ahead…*, never what is being checked. Someone in your workspace approves or rejects it on the run's page in Tamtree; see [Stopping to ask a person](../runs/approvals.md). The visitor can never approve it themselves, in any setting: their message is what asked for the risky action in the first place, so letting them approve it would remove the check.

While the crew is working or waiting, the visitor can stop their own request with *Cancel this request*.

## Files visitors can attach

Visitors can attach files to a message: images (PNG, JPEG, GIF, WebP), text, Markdown, CSV and PDF, up to 5 MB each unless your operator changes the limit. Tamtree refuses text files that look like they contain passwords or keys. Each visitor can only ever use their own files.

## Look and feel

Apart from the colour and header, the widget needs no setup. It animates opening and closing, new messages and the unread badge, and it turns the motion off for visitors who have asked their device for less motion.

## Safety

Messages from a widget are treated as coming from someone you do not know. The same [trust rules](../agents-and-ai/personas-and-policies.md) and approvals apply as for any crew run, and the workflow's own rules apply to every message. Set a rate limit to limit abuse.

## Next

- [Embedding the widget](../../developer-guide/embed/widget-embed.md) covers the snippet forms, security and upload limits in detail.
- [Agents](../agents-and-ai/agents.md) shows how to set up the crew's lead agent.
