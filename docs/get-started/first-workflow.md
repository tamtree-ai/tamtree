# Your first workflow

Build a two-step workflow, run it, and look at what each step did. It needs no AI model, so it works on a fresh install.

!!! info "Before you start"
    For anyone new to the app. You need Tamtree running and an account; [Try it on your computer](try-it.md) sets both up. Takes about 10 minutes.

## What you will build

A [pipeline](key-ideas.md#pipeline) with two [steps](key-ideas.md#step). A Manual Trigger starts it when you click Run. A Set Fields step then adds a field called `greeting` to the data passing through. That data travels between steps as [items](key-ideas.md#item); a Manual Trigger sends one empty item.

```mermaid
flowchart LR
    A["Manual Trigger<br/>starts the run"] -- "one empty item" --> B["Set Fields<br/>adds greeting"]
    B -- "{ greeting: 'hello from my first workflow' }" --> C(["Run finished"])
```

## Steps

1. In the menu on the left, open **Workflows**, then click **New workflow**.
2. Pick **Step by step**. That is a pipeline. Give it a name, or keep the one suggested, and click **Create & open canvas**.

    The editor opens with one step already on the canvas: **Manual Trigger**. Every new workflow starts with it.

3. Click the round **+** button just to the right of the Manual Trigger step. The **Add a step** window opens. In its search box (*Search all steps…*), type `set fields` and pick **Set Fields**.

    The new step appears after the trigger, already connected to it. If its settings do not open on the right, double-click the step.

4. In the step's **Fields** setting, click **+ Add field**. A row with two boxes appears. Type `greeting` in the first box (its hint says *field name*), and `hello from my first workflow` in the second (*Type a value…*).
5. Wait a moment. The editor saves on its own about a second after each change, and shows **Saved** when it has. You can click **Save** to save at once.
6. Click **Run**. A status chip shows the run's progress and changes to **Run finished** after a few seconds.

## Check it worked

1. On the status chip, click the small button at its right end (its tooltip says *Run details*). In the menu that opens, click **View details**. The run's own page opens.
2. In the list headed **Step by step** you see `1 · Manual Trigger` and `2 · Set Fields`. The page selects the last step and shows its output, which includes `"greeting": "hello from my first workflow"`.
3. Open **Runs** in the left menu. Your run is at the top. The Runs list calls a finished run **Done**; the editor's chip said *Run finished*, and both mean the same.

## If something goes wrong

If the run never finishes, the workers (the part of Tamtree that carries out runs) may not be running. Run `docker compose ps -a` in `deploy/docker` and check that the `tamtree` container shows `Up`.

If the output has no `greeting`, open the Set Fields step again and check that the field has both a name and a value. Then save and run again.

## Try the Composer

The [Composer](key-ideas.md#composer) is the chat panel down the left side of the editor. If you do not see it, press ⌘\ (Ctrl+\ on Windows and Linux). It can add steps for you from a plain description.

!!! warning "Needs a model"
    The Composer uses an AI model, so it needs a [model profile](key-ideas.md#model-profile), which means an account and API key with a provider such as Anthropic or OpenAI. On a fresh install the panel shows a link to add a model instead of a text box. Set one up with [Adding a model](../user-guide/models/add-a-model.md) first, or stop here: the workflow you built above is complete.

1. Find the box at the bottom of the Composer that says *Describe a change…*.
2. Type what you want, for example `add a step that tells the team when this runs`, and click **Send**.
3. The proposed steps appear on the canvas marked **✦ Proposed**, and a bar counts the changes. Nothing is part of your workflow yet.
4. Click **Apply to canvas** to keep them, or **Discard** to drop them. The editor saves applied changes on its own. To take back an applied change, press ⌘Z (Ctrl+Z on Windows and Linux) or click **Undo** on the Composer's reply. One undo removes everything a single request added.
The Composer will not connect your accounts for you. If a new step needs a [credential](key-ideas.md#credential), such as a Slack login, it lists that under its reply as an open item. Click the item to open the step and finish it.

## Next

- [Data between steps](../user-guide/workflows/data-between-steps.md) explains the items that move between steps.
- [Triggers](../user-guide/starting/triggers.md) shows how to start a workflow on a schedule or from a web request.
- [Adding a model](../user-guide/models/add-a-model.md) sets up the model profile that agents and the Composer need.
