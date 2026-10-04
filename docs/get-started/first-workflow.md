# Your first workflow

Build a two-step workflow, run it, and look at what each step did. It needs no AI model, so it works on a fresh install.

!!! info "Before you start"
    For anyone new to the app. You need Tamtree running and an account; [Try it on your computer](try-it.md) sets both up. About 10 minutes.

## What you will build

A [pipeline](key-ideas.md#pipeline) with two [steps](key-ideas.md#step). A Manual Trigger starts it when you click Run. A Set Fields step then adds a field called `greeting` to the data.

```mermaid
flowchart LR
    A["Manual Trigger<br/>starts the run"] -- "one empty item" --> B["Set Fields<br/>adds greeting"]
    B -- "{ greeting: 'hello from my first workflow' }" --> C(["Run finished"])
```

## Steps

1. In the menu on the left, open **Workflows**, then click **New workflow**.
2. Pick **Step by step**. That is a pipeline. Give it a name, or keep the one suggested, and click **Create & open canvas**.

    The editor opens with one step already on the canvas: **Manual Trigger**. Every new workflow starts with it.

3. Click the **+** button after the Manual Trigger step. In the search box, type `set fields` and pick **Set Fields**.

    The new step appears after the trigger, already connected to it, and its settings open on the right. If they do not open, click the step.

4. In the step's **Fields** setting, add one field. Name it `greeting` and give it the value `hello from my first workflow`.
5. Click **Save**. The editor does not save on its own, so save before you leave the page.
6. Click **Run**. The run status in the toolbar changes to **Run finished** after a few seconds.

## Check it worked

1. Click **Run details**, then **View details**. The run's page opens.
2. Under **Step by step** you see `1 · Manual Trigger` and `2 · Set Fields`. The page selects the last step and shows its output, which includes `"greeting": "hello from my first workflow"`.
3. Open **Runs** in the left menu. Your run is at the top, marked **Done**.

## If something goes wrong

If the run never finishes, the workers may not be running. Run `docker compose ps -a` in `deploy/docker` and check that the `tamtree` container shows `Up`.

If the output has no `greeting`, open the Set Fields step again and check that the field has both a name and a value. Then save and run again.

## Try the Composer

The [Composer](key-ideas.md#composer) is the chat panel on the right of the editor. It can add steps for you from a plain description. It needs a [model profile](key-ideas.md#model-profile); without one, the panel shows a link to add a model.

1. Click an empty part of the canvas, so no step is selected. The Composer panel shows a box that says *Describe a change…*.
2. Type what you want, for example `add a step that tells the team when this runs`, and click **Send**.
3. The proposed steps appear on the canvas marked **✦ Proposed**, and a bar counts the changes. Nothing is part of your workflow yet.
4. Click **Apply to canvas** to keep them, or **Discard** to drop them. One undo removes everything a single request added.
5. Click **Save**.

The Composer will not connect your accounts for you. If a new step needs a [credential](key-ideas.md#credential), such as a Slack login, it lists that under its reply as an open item. Click the item to open the step and finish it.

## Next

- [Data between steps](../user-guide/workflows/data-between-steps.md) explains the items that move between steps.
- [Triggers](../user-guide/starting/triggers.md) shows how to start a workflow on a schedule or from a web request.
- [Adding a model](../user-guide/models/add-a-model.md) sets up the model profile that agents and the Composer need.
