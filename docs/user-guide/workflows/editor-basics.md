# Editor basics

Find your way around the workflow editor: add and connect steps, change their settings, run the workflow, and publish it so its trigger turns on.

!!! info "Before you start"
    For people who build workflows in the app. [Your first workflow](../../get-started/first-workflow.md) is a short guided version of this page. Takes about 15 minutes.

## Create a workflow

1. Open **Workflows** in the left menu and click **New workflow**.
2. Under *How should it work?*, pick **Step by step** for a [pipeline](../../get-started/key-ideas.md#pipeline) or **AI crew** for a [crew](../../get-started/key-ideas.md#crew).
3. Type a name and click **Create & open canvas**.

A new workflow starts as a draft. You can test it straight away; it only runs on its own after you publish it and turn it on.

## The parts of the editor

```mermaid
flowchart LR
    C["Composer<br/>(left, ⌘\\ hides it)"] --- V["Canvas<br/>your steps and arrows"] --- S["Step settings<br/>(right)"]
```

- The Composer, down the left side, builds steps from a description. [Build a workflow by describing it](describe-it.md) covers it.
- The canvas, in the middle, shows your steps as boxes and the arrows between them.
- The step settings open on the right for the step you are editing.

Across the top are a **Workflows** link back to the list, the workflow's name (click it to rename), and a chip saying whether it is *Step-by-step* or *AI crew*. The editor opens in focus mode, with its controls as small floating buttons. Press ⌘. (Ctrl+. on Windows and Linux) to switch to the full toolbar and back.

## Work with steps

| To | Do this |
|---|---|
| Add a step | Click **Add step** on the canvas, or press `/`. Search in the **Add a step** window and pick one. On a crew the button is **Add member**. |
| Add a step after another | Click the round **+** to the right of the last step. |
| Connect two steps | Drag from the dot on the right of one step to the dot on the left of the next. |
| Move a step | Drag it. |
| Open a step's settings | Double-click the step, or select it and click **Configure step** at the right edge of the canvas. |
| Delete a step | Select it and press Delete or Backspace, or click **Delete step** at the bottom of its settings. **Duplicate step** sits next to it. |
| Undo or redo | Click **Undo** or **Redo** on the canvas, or press ⌘Z and ⇧⌘Z. |

### Keyboard shortcuts

On Windows and Linux, use Ctrl where these show ⌘.

| Keys | What it does |
|---|---|
| ⌘Z | Undo |
| ⇧⌘Z or ⌘Y | Redo |
| ⌘K | Open the command palette: type a command, or the name of a step to jump to it |
| `/` | Add a step |
| ⌘\ | Hide or show the Composer dock on the left |
| ⌘. | Switch focus mode on or off |
| ⇧⌘F | Expand the run drawer, the panel that lists a run's steps while you watch it in the editor |
| ⌘E | Open a Code step's code in a full-size editor |
| V, H | Switch between the select tool and the hand tool; hold Space to pan |
| Esc | Close whatever is on top |

## Settings every step has

Every step's settings end with a card called **Error handling & retries**:

- **Retry if it fails**: try the step again, up to the number in *How many times* (1 to 10).
- **When it fails anyway**: *Stop the run*, *Carry on to the next step*, or *Send it down the error output*, so a separate branch can deal with the failure.
- **Give up after**: the most time, in seconds, the step may take. Empty means 2 minutes; the most you can set is 15 minutes.
- **Note**: a short note shown as a badge on the step's box.

## Saving

The editor saves on its own about a second after you stop making changes. The save label says **Saving…** and then **Saved**, with how long ago. **Save** saves at once; use it just before you run or publish if you want to be sure. If you try to leave with changes not yet saved, the editor asks first.

Some workflows are managed from code, for example written in Python and pushed with `tamtree push`. Those show a *managed by code* chip next to their name. They never save on their own, and **Save** asks you to confirm, because the next push from code overwrites your edit.

## Run it to test

Click **Run draft** on a pipeline, or **Test chat** on a crew. If you cannot see it, press ⌘. to show the full toolbar. A test run runs your draft, and you can watch it step by step. Steps that reach the outside world, such as sending an email, calling an API with POST or uploading a file, run as a **dry run** unless you choose otherwise: they build their request and send nothing. The next section explains how to choose.

- A status chip shows the run's progress, with a **Stop** button while it is running. When it finishes, the chip says **Run finished**.
- The small button at the right of the chip (*Run details*) has **View details**, which opens the run's own page, and **Stop showing this run**.
- The arrow next to **Run** (*Run options*) has **Test data…**, a shortcut that opens the trigger's settings at its test data. That is the data the trigger hands to the first step on a test run. There is only one place it is kept.

### Choose which steps really send

A step that sends, posts, writes or charges is a *side-effecting* step. In a dry run it does everything except the sending: it fills in its settings, builds the request, and shows it on its **Sent** tab. It then hands the next step a placeholder in place of a real response. A step after it that needs the real result, such as an upload that needs the audio file a dry-run step would have made, fails and says the step before it ran as a dry run.

The **Sends** button next to **Run draft** says what the next run will do: **All dry**, a count such as **2 live · 1 dry**, or **All live**. The same button sits in a step's panel next to **Test step** and **Continue from here**, and beside **Run from here**. All of them share one setting for the workflow, so a step you set Live in its panel also sends when you click **Run draft**. The run buttons repeat it in their label, for example **Run draft · dry** or **Run draft · 2 send**.

Click **Sends** to see and change it:

1. Under **This run**, it lists every step that button will run, in order. Steps that send nothing are grouped on one line, marked *uses pin*, *mocked* or *runs first* where that applies.
2. Each side-effecting step has a **Dry | Live** switch and shows where a live send goes, such as `POST api.example.com` or `s3://your-bucket`.
3. **All dry** and **All live** set every step at once. In a step's panel, **Live up to here** makes that step and every step it depends on live, and keeps everything after it dry. Use it to make real audio without uploading it yet.

The setting lasts until you close the tab, and starts as all dry. When a test case is picked, the case's own list of live steps applies instead, and changing it here edits the case.

Hover over a run button, or open **Sends**, to see the plan on the canvas: steps the run will not touch fade, and each side-effecting step shows **Will send**, **Dry run** or **Can't dry-run**. A step that will get a dry-run step's placeholder says so under its name.

!!! warning
    Some steps cannot run as a dry run, such as the YouTube, Instagram, Facebook and TikTok uploads. In a dry run the run stops at the first of them. Set it Live, or mock it in a test case, to run past it.

When a run will send for real, or has a step that cannot dry-run, Tamtree asks first. The window lists the steps that will send and where, and the steps that cannot dry-run, each with **Set Live**. It does not ask again in the same session for the same live steps.

While the run goes, a banner at the top of the canvas says **Dry run · nothing is sent** or **Live · sending for real**, with how many steps send and how many stay dry. When the run ends it stops glowing and says what happened, such as **Dry run · nothing was sent**. Each side-effecting step shows **Dry run** or **Sent** under its name, and the run's chip says **Dry run** or a count such as **2 sent · 1 dry**.

### Run part of a workflow

To test one step without running everything before it again, open the step's settings and click **Run from here**. The settings say how many steps after it will run as well.

### Pin a step's output

After a step has run successfully, click **Pin output** in its settings. The step then keeps that output and stops running; its settings say *Pinned — this step won't run.* Later steps use the pinned output, so you can work on them without calling an outside service each time. Click **Unpin** to make the step run again. <!-- docs-lint: quote -->

A trigger has a **Pinned start data** card instead, where **Add sample data** sets what it sends on test runs. This is the same test data that **Test data…** opens.

### Test with a run saved as a test case

**Save as test case** on a run keeps the run's input and pins the output of every step that succeeded. Each pin also keeps the settings that made it. A step that failed has no pin and runs.

With that test case picked in **Tests**, a pinned step's settings show the settings that made its output, and you can't change them there. When the workflow has changed since, the panel says how many settings differ.

To change a pinned step, click **Edit**. Tamtree lists the settings that differ and the pinned steps after it that use its output. Your edits change the workflow, not the test case. Then choose:

- **Use my draft settings** unpins the step and those later steps, so they run with the workflow's settings. The test case keeps their recorded output: **Compare** in the step's output sets the new output against it, and **Pin again** pins it back.
- **Put these settings back in the draft** copies the recorded settings into the workflow, so the pin still matches.

In **Evals**, a test case saved from a run replays only the pins on steps that send something, so it tests every other step. The test case's page says how many steps it tests, and **Keep in Evals** replays a pin there too.

## Workflow settings

Open the **More actions** menu (…) and choose **Workflow settings**. The window, titled *Flow settings*, holds:

- **If this flow fails**: another workflow to run when this one fails, or *Do nothing*. That workflow should start with an Error Trigger, which receives what went wrong; see [Workflows that work together](workflows-together.md#when-it-fails).
- **Variables**: values the whole run can read and change, each with a name, a type and an optional starting value. Click **Add variable** to add one. Steps read them as `$vars["name"]`.
- A button to change the workflow's kind, from pipeline to crew or back.

## Publish and turn it on

```mermaid
flowchart LR
    D["Draft<br/>you edit and test it"] -- "Publish" --> V["Version 1, 2, 3…<br/>saved copy"]
    V -- "Active switch on" --> A["Trigger runs<br/>the published version"]
```

A draft does not run on its own. To let its trigger start runs:

1. Click **Publish**. Tamtree saves the current draft as a new version. If the workflow has [evaluations](../../get-started/key-ideas.md#evaluation) attached, the button says **Gating…** while they run, and the version is only published if they pass.
2. Open the menu next to **Publish**, which shows *Draft* or the current version, such as *v3*. Turn on the **Active** switch. Its note reads *Triggers run the published version*.

You can keep editing the draft after you publish. Changes reach the running workflow only when you publish again.

**Version history…**, in the same menu and in **More actions**, lists every published version and what changed between them. **Compare** shows the differences with another version or with the current draft. **Roll back to this version** publishes an older version again, through the same evaluation check.

## The Workflows list

The Workflows page lists every workflow as cards or as a table. The tabs at the top are *All*, *Recently run*, *Recently updated* and *Not run in 30 days*. Use the search box, the **Folder**, **Tag**, **Type** and **Status** filters, and **Sort** to find one.

Each workflow's menu (*Actions for …*) has **Open**, **Pin**, **Rename**, **Duplicate**, **Export**, **Organize** (folders and tags) and **Remove**. **Remove** asks you to confirm, and cannot be undone.

## Next

- [Data between steps](data-between-steps.md) explains what steps pass to each other.
- [Using values from earlier steps](expressions.md) shows how a step's settings can read data from the steps before it.
- [Triggers](../starting/triggers.md) covers every way a workflow can start.
