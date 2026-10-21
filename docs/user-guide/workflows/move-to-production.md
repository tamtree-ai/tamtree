# Move a workflow to production

Export a workflow you have tested in one workspace, then import it into another, such as production. Import it again later to update the same workflow there.

!!! info "Before you start"
    For people who build workflows. You need a workflow that works where you built it, and an account in the workspace you are moving it to. Takes about 10 minutes the first time, and 2 minutes after that.

## What it is

Export downloads a workflow as one file. It holds the workflow, the workflows it calls, its agents, skills, personas, policies and knowledge base settings, and, if you ask for them, its evaluations. Credentials and models travel as placeholders: when you import, you connect each one to the other workspace's own.

```mermaid
flowchart LR
    L["Local workspace<br/>(tested, published v7)"] -- "Export" --> F["support-triage-template.zip"]
    F -- "Import workflow" --> P["Production workspace<br/>new draft on the same workflow"]
    P -- "Publish<br/>(runs the evaluation gate)" --> Live["v8 live in production"]
```

The first import creates the workflow. Every import after that adds a **new draft** to the same workflow, so its triggers, webhook URL and run history stay where they are. The version that is live keeps running until you publish the new draft.

## Export it

1. Open the workflow and choose **More actions → Export…**. From the Workflows list you can also open a row's menu and choose **Export**.
2. Choose the version:
    - **Published version** (the default) is what is live and what passed its evaluations. If the workflow was never published, its draft goes instead, and you are told.
    - **Current draft** includes changes you have not published.
    - **An earlier version** exports one you published before.
3. Tick **Include evaluations** to bring the evaluation suites that gate the workflow, with their test cases. Leave it off if the cases contain real customer data that must stay where it is; the file is checked for secrets either way.
4. Choose **Download**.

## Import it

1. In the other workspace, open **Workflows** and choose **Import workflow**.
2. Choose the file.
3. Connect each credential and model. On a second import, the ones you chose last time are already filled in.
4. If the workflow was imported here before, choose **Update** for it (the default) or install a copy. Agents, skills and the other parts that came from the earlier import are offered an update too.
5. Choose **Import as drafts**.

Nothing turns on by itself. The last screen lists what is left to do, with **Publish** one click away:

| On the list | What to do |
|---|---|
| Reconnect tools | Tools never travel. Attach this workspace's equivalents to the agents. |
| Add documents to the new knowledge bases | Documents and data-table rows never travel. A knowledge base that was updated keeps its documents. |
| Point callers at the new webhook URL | Only on the first import. An updated workflow keeps its URL. |
| Publish | Runs the evaluation gate first when evaluations came with the workflow. Without them, publishing activates the version straight away. |
| Turn on triggers | Only on the first import. An updated workflow's triggers keep running the published version, and pick up the new one when you publish. |

## What travels

| Travels | Does not travel |
|---|---|
| The workflow and the workflows it calls | Credentials and their values |
| Agents, skills, personas, policies | Tools (reconnect them) |
| Knowledge base settings | Knowledge base documents, data-table rows |
| Evaluations, if you ticked the box | Run history |
| Files a *Load Asset* step loads, up to 5 MB in all | Apps (deploy the App in the target workspace first; the import tells you which) |

## Things to know

- **A Code step's packages** install in the background after the import. A test run waits for them.
- **An App step** needs its App deployed in the target workspace at the same version. The import names any that are missing and will not start until they are there.
- **Updates match by where the file came from**, then by name. A workflow you renamed in production is still found. If nothing matches, the import creates a new workflow.
- **Deleting** something locally does not delete it in production.

## Next

- [Template packages](../../developer-guide/package/templates.md): the file format, and the `tamtree template` commands that do the same from a terminal.
- [Config as code](../../developer-guide/connect/config-as-code.md): move a whole workspace through Git instead of one workflow.
