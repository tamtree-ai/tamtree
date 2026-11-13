# Assets

Keep the files your workflows make, and the brand files they use, in one library.

!!! info "Before you start"
    For anyone who works with files in workflows. Viewing needs any [role](../../get-started/key-ideas.md#member-and-role); uploading, renaming and deleting need the editor role. Takes about 5 minutes.

## What it is

The **Assets** page is your workspace's library of images, audio, video, documents and other files. Files get there in two ways:

- **A workflow saves them.** The **Save Asset** step stores a file a run produced, such as a rendered video and its subtitles.
- **You upload them.** **Upload files** adds brand files such as logos, banners, fonts and clips. A workflow can then read them with **Load Asset** or **List Assets** (see the [step reference](../../reference/node-types.md)).

## Outputs: one card per run

A single run often saves several files together, for example a video, its subtitles, a transcript and a cover image. The library shows these as one **output**:

- The card shows the output's cover image, the workflow that made it, and what it contains ("1 video · 2 images · 1 subtitle track").
- Opening the card lists every file the run saved, with a link back to the run.
- A file you uploaded is an output of its own.

To see every file separately, set **Group by** to **Files**.

## Finding a file

- **Search** matches file names.
- The **kind chips** under the search box show how many files of each kind the library holds; click one to see only that kind. The **tag chips** beside them work the same way, and picking several tags shows files that carry all of them.
- **Filters** narrows by tags, date added and, once anything has been uploaded, source (uploaded or generated). In the Outputs view, filters narrow the files first, so an output shows only its matching files.
- **Cards** and **Table** switch between the picture grid and a denser list. Both are split under date headings: Today, Yesterday, This week, This month, then by month.
- **Sort: Largest first** puts the outputs and files that take the most space at the top.
- Text files such as subtitles, transcripts and JSON show their first few lines on the card, and every file that is not a picture shows its type, such as **SRT** or **JSON**.

## Folders

Files can sit in a folder. At the top of the library, each folder shows as a tile with how many files it holds; click one to see only its files, and **All assets** to go back.

The `knowledge` folder holds files uploaded while setting up a knowledge base. Each one is moved to the trash 24 hours after upload. To keep one, move it to another folder.

## When a file deletes itself

A file that will be deleted without anyone asking says **Deletes in …** on its card and in the table's *Deletes* column. An output shows when its first file goes. This covers:

- files in the `knowledge` folder, 24 hours after upload;
- workflow outputs, when an admin has turned on clearing out old outputs;
- files in the trash, 30 days after they were deleted.

Files with no label stay until someone deletes them.

## Deleting files

Deleting moves files to the **Trash** tab. They stay there for 30 days, and you can restore them until then. After 30 days they are deleted for good.

- To delete one file, open it and choose **Delete asset** from the actions menu.
- To delete a whole output, open it and click **Delete output**.
- To delete several at once, click **Select** on the toolbar, tick the cards or rows, and click **Delete** in the bar at the bottom.

Before anything moves, Tamtree tells you what else uses the files:

- **Other runs.** A workflow that makes the same file twice keeps one copy and shares it, so deleting it removes it from every run that made it.
- **Workflows that load it.** Any workflow whose **Load Asset** step names the file. Only names typed into the step are found, so treat the count as a minimum.
- **Load Asset by name.** If you delete the newest file with a name, a **Load Asset** step that asks for that name loads the next-newest file instead, or finds nothing.

Files in the trash still count toward your workspace's storage. To free the space now, open the **Trash** tab and click **Empty trash**, or **Delete permanently** on one file.

## Clearing out old outputs automatically

An admin can have Tamtree move workflow outputs to the trash once nobody has used them for a while. Open the **Trash** tab and pick a period under **Move unused workflow outputs to the trash**. The page shows how many outputs that would move right now before you save.

- It is off until an admin turns it on.
- "Used" means a run saved or produced the file. A workflow that makes the same file every day keeps it in use.
- Uploaded files are never moved, and neither is any file tagged `keep`.
- Moved files go to the trash first, so you have 30 days to restore them.

