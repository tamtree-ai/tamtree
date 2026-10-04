# Installing a template

Install a ready-made workflow, with the agents, skills and settings it needs, and connect it to your own accounts and models.

!!! info "Before you start"
    For people who build workflows. Installing needs the editor [role](../../get-started/key-ideas.md#member-and-role). Have the credentials and model profiles the template needs ready, or add them first. To build a template for others, see [Template packages](../../developer-guide/package/templates.md). Takes about 10 minutes.

## What it is

A [template](../../get-started/key-ideas.md#template) is a ready-made setup: one or more workflows, plus the agents, personas, skills and trust rules they use. It never brings anyone's credentials, web addresses or data. Instead, it lists what it needs, and you connect each need to your own: your Slack credential, your model, your knowledge base.

Everything installs as drafts. Nothing runs until you publish it.

```mermaid
flowchart LR
    T["Template"] --> N["What it needs:<br/>a Slack credential,<br/>a chat model…"]
    N -- "you pick your own" --> B["Connected"]
    B --> D["Installed as drafts"]
    D -- "you publish" --> L["Live"]
```

## Find a template

Open **Templates**. The tabs show where templates come from: *All*, *By Tamtree*, *From your workspace*, *Verified vendors* and *Community*. Vendor and community templates only appear once an admin turns on the *Community catalog* in [Settings](settings.md#community-catalog).

Filter by readiness:

- *Ready to install*: you already have everything it needs.
- *Needs setup*: you need to add something first, such as a credential of the right type.
- *Blocked*: something it needs cannot be met here. The template's *Readiness* box says what.

Open a template to see a *Preview*, *About* and *Readme*, and on the right its *Readiness*, *Requirements*, *Contents* and *Publisher*.

## Install it

1. On the template's page, click **Install**. The *Import template* window opens.
2. Under *Connect credentials*, pick one of your credentials for each one the template needs. If you have none of the right type, the window says so; add one on the **Credentials** page first.
3. Under *Choose models*, pick a model profile for each model the template needs.
4. If the template contains something with the same name as something you already have, choose *Use my existing "X"* or *Install a copy, named …*. For a knowledge base, a copy starts empty, because templates never carry documents.
5. If the template reaches outside services or adds extensions, it lists them. Read the list and tick *I understand what this package can do*.
6. Click **Install as drafts**.

When it finishes, the window says *Template installed*. **View package** shows what arrived; **Done** closes the window.

## After installing

Everything arrives as drafts. Open each workflow, try it with **Run**, and publish it when you are happy. Publishing goes through the workflow's [evaluations](../runs/evals.md), as for any other workflow. Nothing in a template turns itself on.

Before installing, Tamtree checks the template again for leaked secrets, and checks that every extension it needs exists on your instance. If anything is missing, nothing is installed.

To install a template from a file or web address someone sent you, use **Import from file or URL** on the Templates page.

## Share your own workflow as a template

In the workflow editor, open **More actions** (…) and choose **Publish as template**. Give it a *Title*, *Category*, *Summary* and *Tags*, and click **Publish to workspace**. It then appears under *From your workspace* for everyone in the workspace. Publishing to the public catalog is not available yet.

## Next

- [Template packages](../../developer-guide/package/templates.md) covers building templates for others, with the command line.
- [Editor basics](../workflows/editor-basics.md#publish-and-turn-it-on) shows how to publish what you installed.
