# Build a workflow by describing it

Describe a change in plain words, and let the Composer propose the steps for you. You decide whether to keep them.

!!! info "Before you start"
    For people who build workflows in the app. You need a [model profile](../../get-started/key-ideas.md#model-profile), because the Composer uses an AI model; [Adding a model](../models/add-a-model.md) sets one up. Takes about 10 minutes.

## What it is

The Composer is the chat panel down the left side of the workflow editor. You type the change you want, such as "fetch this feed every morning and post new items to Slack", "add a researcher agent" or "fix this code". The Composer works out the steps and shows them on the canvas as a proposal.

The Composer only edits your draft. It never runs or publishes anything. Nothing becomes part of your workflow until you apply the proposal; once you do, the editor saves it like any other change.

```mermaid
flowchart LR
    Y["You describe<br/>a change"] --> C["Composer plans<br/>and edits"]
    C --> P["Proposal on the canvas<br/>✦ Proposed"]
    P -- "Apply to canvas" --> D["Part of your draft"]
    P -- "Discard" --> X["Canvas unchanged"]
    D -- "autosave" --> S["Saved"]
```

## Where it is

Open any workflow in the editor. The Composer is the dock down the left side, headed **Composer**. Press ⌘\ (Ctrl+\ on Windows and Linux) to hide it and give the canvas more room, and again to bring it back; hidden, it shrinks to a narrow strip you can also click. Hiding it does not stop a request that is running.

**New conversation** at the top of the panel clears the chat and starts again.

## Model profiles

The Composer uses your own [model profiles](../../get-started/key-ideas.md#model-profile), the same ones your workflows use. Tamtree has no model of its own behind it, and there is no separate key to buy. With no profile set up, the panel shows *Add a model profile to use the Composer* and an **Add a model →** link in place of the text box. When you have more than one profile, a menu in the panel picks which one a request uses.

## Steps

1. Open a workflow in the editor.
2. In the Composer, type your change in the box that says *Describe a change…* and send it.
3. Watch the Composer work. Its edits stream into the panel as it makes them, but the canvas does not change while it works.
4. When it finishes, the proposed steps appear on the canvas marked **✦ Proposed**, and a bar says how many changes it proposes. Each change has a row in the panel: point at a row to see which steps it touches, and click it to go to that step.
5. Click **Apply to canvas** to make the changes part of your draft, or **Discard** to drop them. A discarded proposal stays in the panel with **Apply after all**, in case you change your mind.
6. Finish any open items (see below). The editor saves your workflow on its own, as it does after any edit.

## While the Composer works

The canvas is locked while a request is in progress. You cannot add, connect, delete, move or edit steps, and the step settings show *The Composer is editing this flow — your changes are paused.* The Composer works from the workflow as it was when you sent the request, so anything you changed in the meantime would be lost. In a crew, editing members and **Add member** are paused for the same reason. <!-- docs-lint: quote -->

**⏹ Stop** ends a request, from the panel or from the button over the canvas. Stopping is always safe: nothing reaches your draft before you apply it, so there is nothing half-done to undo.

## Undo

One undo takes back everything one applied proposal changed, however many steps that was. Press ⌘Z (Ctrl+Z on Windows and Linux), or click **Undo** on the Composer's last reply. The canvas goes back to exactly how it was before you applied. Redo puts it back again.

## Open items: what it could not finish

The Composer does not guess at some things. It lists them as open items under its reply instead:

- Credentials. It adds a Slack step, but it does not connect your Slack account.
- Choices only you can make, such as which channel or which spreadsheet. Anything picked from a list in your account is yours to choose.
- Values it would have to make up, such as a required setting it has no information for.
- Safety notes about code it wrote (see below).

Click an open item that belongs to a step to open that step's settings and finish the job. Safety notes come first in the list.

## Code steps

When the Composer writes Python for a Code step, Tamtree checks the code before it reaches the proposal:

- It checks the syntax and looks for names that are used but never defined. If it finds a problem, it hands the code back to the Composer to fix, and you never see the broken version.
- It runs the code once in the same sandbox real runs use. If the step before it has pinned data, the test uses that data, so the code meets the shape it will really get. If the test fails, the Composer gets the error and tries once more. If it still fails, the code arrives anyway, with the error as an open item, so you get the work and you know what is wrong.
- It scans for code that deletes files, runs shell commands, reads environment variables, runs text as code, or uses the network. Code that does any of these arrives with a warning badge in the chat and an open item. Tamtree never blocks it, and never test-runs it.

The Composer writes JavaScript when you ask for it. The syntax check and test run only work for Python, so JavaScript arrives with an open item saying it was not checked.

## Pointing it at a step

The chips above the text box show what the Composer will look at. They follow your selection on the canvas. With a step selected, the Composer sees that step's settings, the steps around it, and a sample of the data flowing into it. That is why "fix this code" or "make this retry on failure" work. With nothing selected, say which step you mean.

## What it never touches

- Your credentials. The Composer never sees their values, only that a step needs one.
- Anything outside this workflow. It does not publish, run, delete other workflows or change workspace settings.
- Things it cannot find. When it refers to an agent or another workflow, it uses the id from your workspace, and it tells you when it cannot find something.

## What it keeps

Nothing of its own. A Composer request creates no run, no conversation and no history. The chat stays in the panel while the editor is open and is gone when you leave. Your workflow is saved by the editor's ordinary autosave, the same as if you had made the changes by hand.

## Next

- [Your first workflow](../../get-started/first-workflow.md) has a short Composer exercise.
- [Data between steps](data-between-steps.md) explains the items your steps pass along.
