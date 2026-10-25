# Nightly content queue from a Google Sheet

A Google Sheet becomes a to-do list. Every night the flow:

1. takes the next row whose **Status** is `TODO` and sets it to `In progress`, so no other run can take it;
2. runs your work on that row (the **Do the work** step: replace it with your own);
3. sets **Status** to `DONE`, writes the result, and stamps **Processed at**.

If a run fails, the row is set to `Failed`, the reason goes in **Error**, and **Last run** links to the run, so
whoever owns the sheet can see what happened without opening Tamtree.

On a night when nothing is `TODO`, the run ends quietly with "Nothing to take". That isn't a failure.

## Set it up

1. **Make the sheet.** A tab called `Queue` with a header row: `Title`, `Status`, and whatever columns your work
   needs. Tamtree adds `Result`, `Processed at`, `Error` and `Last run` the first time it writes them. It also adds
   one hidden column of its own, which keeps track of which row is which if someone sorts the sheet.
2. **Connect Google.** Under **Connections**, add a *Google service account* (paste its key JSON), then share the sheet
   with the service account's email as an **Editor**.
3. **Choose the sheet.** Open **Take next record** and **Update record**, pick the connection, paste the
   spreadsheet link and choose the `Queue` tab. The preview shows which row would be taken next.
4. **Put your work in the middle.** Replace **Do the work** with your own steps. The row's columns are on `$json`.
5. **Publish and turn on the schedule.** It runs at 02:00 UTC. Change the time on the trigger.

Want a run as soon as a row is set to `TODO`, without waiting for the night? Swap the schedule and **Take next
record** for one **When a record matches** trigger with the same conditions.
