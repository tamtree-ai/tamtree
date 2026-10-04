# Building a workflow by describing it

The **Composer** is the chat panel on the right of the workflow editor. Describe the change you
want — "fetch this feed every morning and post new items to Slack", "add a researcher agent",
"fix this code" — and it edits the canvas for you. It is an editing assistant, not a runtime:
it changes your draft and stops. Nothing runs, nothing is published, and nothing is saved
anywhere until you save the flow yourself.

![A crew editor with the Composer panel open on the right: suggested prompts, a text input to describe a change, and the canvas on the left showing a lead agent delegating to two crew members](../../assets/screenshots/composer-light.png#only-light)
![A crew editor with the Composer panel open on the right: suggested prompts, a text input to describe a change, and the canvas on the left showing a lead agent delegating to two crew members](../../assets/screenshots/composer-dark.png#only-dark)

---

## 1. Where it is

- **Pipelines** — the Composer is the editor's third column whenever no step is selected. Click a
  step and its settings take that space; click the canvas background to come back.
- **Crews** — the third column carries two tabs. **Build** is the Composer; **Test** is the crew
  chat you exercise the draft with. Both stay live when you switch, so a build in progress keeps
  running while you read the other tab.

## 2. You need a model profile

The Composer runs on **your own** model profiles — the same ones your workflows use. With none
configured it shows an "Add a model" link instead of an input box, and the panel's dropdown picks
which profile a turn uses. There is no Tamtree-hosted model behind it and no separate key to buy.

## 3. What one turn does

You send a message; the Composer plans, then edits. Edits stream into the panel as they happen so
you can watch it work, but **nothing reaches the canvas until the turn finishes**. When it does,
the whole turn lands at once.

While a turn is in flight the canvas is held: you cannot add, connect, delete, drag or edit
steps, and the inspector greys out with "The Composer is editing this flow — your changes are
paused." This is deliberate. The Composer is composing against the flow as it was when you hit
send, so an edit you make halfway through would be overwritten seconds later — you would watch
your own work disappear. On a crew, member edits and **Add member** pause for the same reason.

**⏹ Stop** ends a turn — from the panel or from the chip over the canvas. Stopping is always safe:
since nothing is applied before the turn completes, there is nothing half-finished to undo.

## 4. Undo is one step

A turn that made eleven edits is **one** ⌘Z. Undo restores the canvas exactly as it was before you
sent the message, rather than unwinding the agent's edits one at a time. Redo puts it back.

## 5. Open items: what it could not finish

Some things the Composer will not do for you, and it says so instead of guessing:

- **Credentials.** It will add a Slack step; it will not connect your Slack account.
- **Choices only you can make.** Which channel, which spreadsheet — anything behind a dropdown it
  would have to fetch from your account.
- **Values it would have to invent.** A required field it has no basis for.
- **Safety notes about generated code** (below).

These arrive as a checklist under the reply. Each one that belongs to a step is clickable —
clicking selects that step and opens its settings, which is where you finish the job. Safety
notes sort to the top.

## 6. Code steps

When a turn writes Python for a Code step, the code is checked before it lands:

- **Syntax and undefined names** are checked, and a failure is handed back to the Composer to fix
  rather than shown to you.
- **A test run** executes the body in the real sandbox — against your upstream step's pinned data
  when there is some, so the code meets the shape it will actually see. If it fails, the Composer
  gets the traceback and tries again once. If it still fails, the code lands anyway with the
  traceback as an open item: you always get the work, and you always get told.
- **A safety scan** flags code that deletes files, runs shell commands, reads environment
  variables, executes strings, or reaches the network. Those land with a warning badge in the chat
  and an open item — they are never blocked, and never test-run.

**JavaScript** is written when you ask for it, and flagged as unchecked: the linting and test run
above are Python-only, so a JS body arrives with an open item saying so rather than letting you
assume it was checked.

## 7. Selecting a step first

Selecting a step before you type changes what the Composer is looking at: it sees that step's
current settings, its neighbours, and a sample of the data flowing into it. "Fix this code" or
"make this retry on failure" work because of that — with nothing selected, say which step you
mean.

## 8. What it will not touch

- **Your credentials.** The Composer never sees credential values, only that a slot needs filling.
- **Anything outside this flow.** It edits the open draft. It does not publish, run, delete other
  workflows, or change workspace settings.
- **Ids it was not given.** When it references an agent or another workflow, the id comes from
  your workspace listing; it will tell you it could not find something rather than invent one.

## 9. Nothing is recorded

A composer turn writes no run, no conversation and no history row — it is an editing session, not
an execution. The transcript lives in the panel for as long as the editor is open and is gone when
you leave. Your **flow** is saved by the ordinary editor autosave, exactly as if you had made the
edits by hand.
