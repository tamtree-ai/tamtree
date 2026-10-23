# Work through a Google Sheet, one row at a time

Use a Google Sheet as a to-do list: each run takes the next row that needs doing, works on it, and marks it done.

!!! info "Before you start"
    For people who build workflows in the app. You need a Google Sheet with a header row, and a workspace you can edit. About 15 minutes.

## What it is

Four steps and one trigger work with a list of records. Each record is one row of a sheet, and each column of the header row is a field.

| Step | What it does |
|---|---|
| **Take next record** | Takes the next row that matches your conditions and marks it as taken, so no other run picks it up. |
| **Update record** | Writes values back to a row. By default to the row this run took, so there is nothing to map. |
| **Find records** | Reads the rows that match your conditions. Changes nothing. |
| **Add record** | Adds a row. |
| **When a record matches** | A trigger. Checks the sheet on a schedule and starts a run for each row that matches. |

Every item these steps send on carries the row's values as fields, so later steps use them as `$json['Title']`, `$json['Topic']` and so on. See [Using values from earlier steps](expressions.md).

```mermaid
flowchart LR
    S["Schedule:<br/>every night"] --> T["Take next record:<br/>Status is TODO"]
    T --> W["Your steps:<br/>make the video"]
    W --> U["Update record:<br/>Status = DONE"]
    T -. "nothing to do" .-> E["Run ends quietly"]
```

## When to use it

Use **Take next record** when people add work to a sheet and a workflow should get through it one row at a time: a video for each topic, a post for each idea, a reply for each lead.

Use **Find records** to look something up, such as the row for a customer's email, or to read rows for a report.

Use the **When a record matches** trigger when a run should start soon after a row is ready, instead of at a fixed time.

## Connect Google

The steps reach your sheet through a connection. Add one under **Connections**, then pick it on each step.

| Connection | What you do |
|---|---|
| **Google (Tamtree bot)** | Nothing to download. Tamtree makes a Google account for your workspace; share your sheet with its email as an Editor. It is listed only where whoever runs Tamtree has set it up. |
| **Google service account** | Create a service account in your own Google Cloud project, download its key file, and paste the whole file. Share the sheet with the service account's email as an Editor. |
| **Google API** | Sign in with a Google account, through an OAuth client you created yourself. |

If a step can't open the sheet, its error says which email to share the sheet with.

## Take the next row, then mark it done

1. Add a trigger, such as **Schedule**, and after it a **Take next record** step.
2. Under **List**, choose the connection, paste the spreadsheet's link and choose the tab.
3. Under **Which record**, add a condition, such as *Status* is *TODO*. Add an order if the row to take first is not the top one, such as *Publish date*, first to last.
4. Open **What it would take**. It shows how many rows match and which one would be taken next.
5. Under **Taking and giving back**, set *Mark it as taken in column* to *Status*. People looking at the sheet then see *In progress* while the run works on the row.
6. Add your own steps after it. They receive the row's values.
7. At the end, add an **Update record** step with the same list. Leave *Which record* on *The record this run took* and fill *Columns to write*, such as *Status* = `DONE` and *Video* = the link your steps made.

The **Nightly content queue from a Google Sheet** template in the gallery has this shape ready to fill in. See [Install a template](../workspace/install-a-template.md).

## What happens when a run fails

*If the run fails* on **Take next record** decides what happens to the row when the run fails or is cancelled:

- **Put the record back**: the row goes back to how it was, and a later run takes it again.
- **Mark the record as failed**: the claim column gets the *Failed value* (`Failed` unless you change it), so a person can look at it.
- **Leave it taken until the claim runs out**: nothing is written. After *Give up a claim after (minutes)*, 360 by default, the row counts as free again.

The claim time-out also covers a run that stops without finishing at all: its row becomes free again once the time is up.

## Columns for whoever owns the sheet

Each of these is optional. Name a column and Tamtree writes to it. A column that does not exist yet is added to the header row.

| Setting | On | What it writes |
|---|---|---|
| Write the error to column | Take next record, When a record matches | Why the run failed, whether the row is put back or marked failed. |
| Write a link to the run in column | Take next record, When a record matches | A link to the run that took the row. |
| Write the time to column | Update record | The date and time the row was written, in UTC. |

Tamtree also adds one hidden column of its own, `_tamtree`, the first time it takes a row. It records which run holds the row and keeps track of each row if someone sorts the sheet or inserts rows. Leave it in place.

## Start a run when a row is ready

The **When a record matches** trigger checks the sheet every *How often to check (minutes)* and starts a run for each row that matches your conditions. It takes the row for that run first, the same way **Take next record** does, so an **Update record** step at the end finishes it with nothing to map.

| Setting | What it means |
|---|---|
| Records that already match | *Start for them too* works through rows that are already waiting when you turn the workflow on. *Only records that match from now on* skips them. |
| Start a run | *Once per record*, or *Once for all of them*. |
| At most, per check | How many rows one check takes. The rest wait for the next check. At most 25 runs start at once. |

A row starts a run once. It starts another only after it stops matching and then matches again, for example when someone sets its *Status* back to *TODO*.

Run the workflow by hand from the editor and the trigger takes the next matching row, so you can try the steps after it on a real row.

## Check it worked

- On a night when nothing matches, the run succeeds with the note "Nothing to take: no record matches right now." It does not fail.
- After a run, the row shows your *Columns to write*, and *Mark it as taken in column* no longer shows *In progress*.
- A test run in dry-run mode shows the rows it would take and the values it would write under *Sent*, and writes nothing.

## If something goes wrong

| What you see | What to do |
|---|---|
| "Tamtree can't open this spreadsheet. Share it with … as an Editor." | Share the sheet with that email as an Editor. |
| "this spreadsheet has no tab called …" | Choose the tab again under **List**. Someone may have renamed it. |
| "this run has not taken a record from this list" | Add a **Take next record** step before **Update record**, or change *Which record*. |
| A row stays *In progress* | Its run stopped. The row is free again after *Give up a claim after (minutes)*. |

## Why it works this way

A row is identified by the *Key column* when you name one, and otherwise by the id Tamtree keeps in its hidden column. A row number changes when someone sorts the sheet, and a write to the wrong row is worse than no write.

Two runs can check the sheet at the same moment. Each run writes its claim, reads the row back, and continues only if the row names that run, so only one of them gets it.
