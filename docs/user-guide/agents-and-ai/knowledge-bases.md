# Knowledge bases

Put your own documents where agents and workflows can search them, and keep them up to date.

!!! info "Before you start"
    For people who set up agents. You should know what an [agent](../../get-started/key-ideas.md#agent) is. Takes about 15 minutes.

## What it is

A [knowledge base](../../get-started/key-ideas.md#knowledge-base) holds text that your agents and workflows can search, so they can answer from your own material. The app lists them on the **Knowledge** page.

There are two ways to get text into a knowledge base:

| | Built-in sources | A workflow |
|---|---|---|
| Where you set it up | Knowledge → your knowledge base → **Add documents** | The workflow editor |
| What it can read | Uploaded files, web pages, a whole website, a folder on the server, an API you describe | Anything a workflow can reach |
| What it can do to the text | Remove personal data, summarize it, run a script on it, keep only part of a web page | Anything you can build |
| Keeping it up to date | Built in: pick how often to sync and it reads again what changed | Your workflow's trigger |
| What you build | Nothing | A workflow |

```mermaid
flowchart LR
    S["Files, web pages,<br/>a website, an API"] -- "built-in sources" --> K[("Knowledge base")]
    W["A workflow"] -- "Index into knowledge step" --> K
    K -- "attached" --> A["Agent"]
    K -- "Knowledge search step" --> F["Workflow"]
```

## Create a knowledge base

Open **Knowledge** and click **New knowledge base**. Setup has five numbered steps. Each step opens when the one before it is done; later steps stay visible but locked.

1. **Name it.** Type a name and click **Save and continue**. This saves the knowledge base as a **draft**.
2. **What is this knowledge for?** Pick the closest card, or **None of these** to choose every setting yourself.
3. **Where should it live?** Pick a vector store connection or a knowledge provider.
4. **What's going in?** Pick where the first documents come from, such as **Upload files** or **Paste text**, or **I'll add content later**. Uploaded files go to the `knowledge` folder in **Assets** first, and the step is done only once they are there. They are deleted 24 hours after upload, so finish within a day or upload them again. A provider that fills itself marks this step *Not needed*.
5. **How should we prepare it?** Change the preparation stages if you want, and the *Embedding model* under *How should it work?*.

Click **Finish**. The knowledge base becomes usable and its documents start indexing.

### Drafts

Setup saves as you go. Until you click **Finish**, the knowledge base is a draft:

- It is listed on **Knowledge** with a **Draft** badge and how many steps are done. Click it to carry on where you left off.
- Agents can't attach it, and workflows and searches can't use it.
- Its documents are not indexed yet.

To add more later, open the knowledge base and click **Add documents**. You can upload files, add from a service, add from a link (turn on *Index the whole site, not just this page* to read a whole website, with *Most pages to index* and *Use the site's sitemap*), use a folder on the server, or paste text. **Sync now** reads every source again straight away.

Uploaded files always go to the `knowledge` folder in **Assets** first. Tamtree keeps no copy of a file once it is indexed, so **Re-ingest** on an uploaded document reads the file from Assets again. That works for as long as the file is there: 24 hours after upload, or longer if you move it out of the folder. After that, the document says it needs the file again; choose **Re-upload…** and pick it.

Each document in the *Documents* table shows its status: *Queued*, *Processing*, *Ready* or *Failed*. Agents can only find documents that are *Ready*.

## Start with the built-in sources

They cover most needs, including several that look as if they would need a workflow: syncing again on a schedule, reading a whole website, leaving a page's menu bar out, summarizing long documents with an AI model, and removing personal data before anything is stored.

Use a workflow when shaping the text is the hard part:

- The records need joining, for example tickets from one API and customers from another, and the useful document combines both.
- They need filtering or branching: index the resolved tickets, skip the rest, and send escalations somewhere else as well.
- The source needs a kind of sign-in that no built-in source supports.
- The same run has to do something else too, such as post to Slack, open an issue or write a row, and indexing is one step of it.

## The three knowledge steps

| Step | What it does |
|---|---|
| Knowledge search | Looks up a question and passes on the matching passages. |
| Split text | Breaks text into the pieces a knowledge base stores. |
| Index into knowledge | Adds documents to a knowledge base, or updates them. |

You do not need Split text. Without it, Index into knowledge splits the text using the knowledge base's own settings, which is the right choice unless you have a reason to differ. Add it when you want to see, filter or add to the pieces before they are stored.

### Running it again is safe: the Document key

Index into knowledge identifies each document by its *Document key*. When a later run uses the same key, it replaces that document instead of adding a copy. A workflow that runs every night keeps the knowledge base the same size instead of doubling it.

Use something from the source that does not change, such as a web address, a record id or a file path. If you leave the key empty, the text itself becomes the key. An unchanged document is still not added twice, but if the text changes you get a new document and the old one stays. If you have an id, use it.

Tamtree does not process a document again if its content has not changed, so a nightly run over documents that rarely change costs nothing.

## Each knowledge base picks its own model and store

A knowledge step only names a knowledge base. The knowledge base decides which embedding model turns text into searchable form and where that is stored. The same model always stores and searches the same text, and no step can break that.

The downside: a collection already in a vector store that is not set up as a Tamtree knowledge base cannot be reached from a workflow. Bring that data into a knowledge base instead. It can use a connection to that same store if the data has to stay there, and you gain search settings, agent attachment and answer checking along the way.

## Use what you stored

A document a workflow added is the same as any other. It shows in the documents table with the run that added it, is searched with the same settings, and can be reached in three ways:

- Attach the knowledge base to an agent, under Agents → your agent → Knowledge. The agent searches it when it needs to.
- Use the Knowledge search step in any workflow.
- Try questions in the playground on the knowledge base's own page, to see what a search returns.

The knowledge base's page also shows which workflows add to it, what their recent runs added, and when it was last updated.

## Two templates to start from

Both are in the template gallery, and each installs its own knowledge base, so they work in an empty workspace.

*Crawl a site into a knowledge base* fetches a page, cleans it to the text you want with a Code step, splits it and indexes it. Use it when a page needs cleaning that the built-in web page source cannot do. If you only need "index this page without the menu bar", the built-in source does that with a CSS selector, and you need no workflow.

*Index an API into a knowledge base* calls an API, turns each record into a document with a Code step, and indexes them. Use it when the records need joining, reshaping or filtering. A plain feed that needs none of that is better described once under **Knowledge** as a source, which then keeps itself up to date.

!!! warning "Both templates use a Code step"
    On Tamtree Cloud, Code steps only run on dedicated instances, so neither template runs on a shared instance. Use the built-in sources there; they handle websites, folders, APIs, removing personal data and summarizing without a workflow. Self-hosted instances run Code steps as normal.

## Next

- [Agents](agents.md) shows how to attach a knowledge base to an agent.
- [Data between steps](../workflows/data-between-steps.md) helps when a workflow shapes records before indexing them.
