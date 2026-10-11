# Installing a template

Install a ready-made workflow, with the agents, skills and settings it needs, and connect it to your own accounts and models.

!!! info "Before you start"
    For people who build workflows. Installing needs the editor [role](../../get-started/key-ideas.md#member-and-role). Have the [credentials](credentials/index.md) and [model profiles](../models/add-a-model.md) the template needs ready, or add them first; adding a model profile needs an admin. To build a template for others, see [Template packages](../../developer-guide/package/templates.md). Takes about 10 minutes.

## What it is

A [template](../../get-started/key-ideas.md#template) is a ready-made setup: one or more workflows, plus the agents, personas, skills and trust rules they use. It never brings anyone's credentials, web addresses or data. Instead, it lists what it needs, such as a Slack credential or a chat model, and you connect each need to one of your own.

Everything installs as drafts. A workflow only runs on its own once you publish it and turn it on.

```mermaid
flowchart LR
    T["Template"] --> N["What it needs:<br/>a Slack credential,<br/>a chat model…"]
    N -- "you pick your own" --> B["Connected"]
    B --> D["Installed as drafts"]
    D -- "you publish<br/>and turn on" --> L["Live"]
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

Tamtree checks the template for leaked secrets once more on your side, whoever published it, and checks that every extension it needs (extra step types or knowledge sources from plugins) is installed on your Tamtree. If anything is missing, nothing is installed.

When it finishes, the window says *Template installed*. **View package** shows what arrived; **Done** closes the window.

## After installing

Everything arrives as drafts. For each workflow:

1. Open it and try it with **Run**.
2. Click **Publish**. If [evaluation](../runs/evals.md) suites are attached to it, it must pass them; with none attached, it publishes straight away.
3. Open the menu next to **Publish** and turn on **Active**, so its trigger starts runs. Until then, a webhook does not answer and a schedule does not fire.

To install a template from a file or web address someone sent you, use **Import from file or URL** on the Templates page.

## Share your own workflow as a template

In the workflow editor, open **More actions** (…) and choose **Publish as template**. Give it a *Title*, *Category*, *Summary* and *Tags*, and click **Publish to workspace**. It then appears under *From your workspace* for everyone in the workspace. Publishing to the public catalog is not available yet.

## Next

- [Template packages](../../developer-guide/package/templates.md) covers building templates for others, with the command line.
- [Editor basics](../workflows/editor-basics.md#publish-and-turn-it-on) shows how to publish what you installed.
