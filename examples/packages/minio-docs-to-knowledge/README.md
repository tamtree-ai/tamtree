# Index a MinIO folder into a knowledge base

The worked example of **processing a list one item at a time**: list the objects
under a prefix, hand each one to a sub-workflow, and finish with a single line
saying how the run went.

```
start ─▶ minio.list_objects ─▶ Loop (for_each, 1 per pass) ─── status ──▶ Aggregate ─▶ report
                                      │
                                      └── body: index-one-document
                                          trigger ▸ read ▸ summarize ▸ split ▸ index ▸ Return
```

## Why a sub-workflow and not one long flow

Every node already loops over its input items, so a five-step chain would index
the whole prefix without a Loop node anywhere. What that shape cannot do is fail
one document without failing the run, retry a single document, or say afterwards
which ones worked. The Loop buys per-item isolation, and the body is a separate
published flow because that is what one pass *is* — a child workflow with its own
step timeline.

## What each piece is doing

- **`minio.list_objects`** emits one item per object and pages through the whole
  prefix. That per-object fan-out is what the Loop consumes.
- **`batch_size: 1`** makes a pass mean one document. **`on_item_error: skip`**
  sends a failed pass to `failed` and carries on — three bad PDFs out of two
  hundred cost you three documents, not the run.
- **`max_iterations: 500`** is a ceiling, not a hint. A prefix needing more
  passes is refused *before the first one runs*, naming the numbers, rather than
  processed part way and reported as a success.
- **The body's `Return` step** is what makes the last stage possible. Without it
  a caller reads back "whichever step sorted last with a non-empty output",
  which is a guess — and a body ending in a notification would hand the loop the
  notification's reply.
- **The `status` output** carries one record per pass, succeeded or failed, with
  the input it was given and the output it produced. `main` cannot answer "what
  happened to document 37": it holds the bodies' items with nothing tying one
  back to its document, and a pass that produced nothing does not appear at all.

## Keeping the connector installed

`plugins/*` are workspace members so the repo's gates cover them, but they are
**not in the default install** — and `uv sync` (which `make bootstrap` runs as
`uv sync --all-extras`) prunes them. When it happens the nodes vanish and flows
using them stop validating with `unknown node type 'minio.list_objects'`.

```bash
uv sync --all-packages          # installs the workspace members, connector included
```

Re-run it after any `uv sync` or `make bootstrap`. (`uv run` on its own does not
prune it — it was `uv sync` both times this bit during development.)

## Installing it

The CLI takes the directory as it stands — no zip, no restart, no pip:

```bash
tamtree template install examples/packages/minio-docs-to-knowledge/template \
  --workspace <workspace-id> \
  --credential minio=<your-minio-credential-id>
```

The `--credential` binding is not optional. `template.yaml` declares a `minio`
slot rather than shipping a credential — a package that named one would fail the
secret scan — and installing without binding it stops at
`flow 'index-one-document' needs credential slot 'minio' bound`.

To go through the UI instead, the import surface takes a **zip**, so build one
from the package's contents (not the folder itself, or `template.yaml` ends up a
level down and the archive is rejected):

```bash
cd examples/packages/minio-docs-to-knowledge/template
zip -r ../../../../minio-docs-to-knowledge.zip . -x '.*'
```

Everything arrives as a **draft** either way (§17.9).

## Before you run it

1. A **`minio` credential** — endpoint URL, access key, secret. Create it first;
   its id is what the `--credential minio=…` binding above wants.
2. A bucket with something in it. The flow ships pointed at `docs` /
   `handbook/`; change `bucket` and `prefix` on the list step.
3. **Publish the body first.** A Loop resolves its body's *published* version
   when the run is planned, so publish **Index one document** before the parent.
   Skipping it gives `loop node 'each_document' references flow …, which has no
   published version`.
4. The knowledge base needs an **embedding model** set. It ships without one, and
   an upsert into a base with no embedding profile fails per item — which under
   `skip` means a green run with every document on the `failed` output. Check
   the tally, not the run status.

## Making it yours

- **Schedule it.** Swap the Manual trigger for a Schedule trigger. Re-running is
  safe: the body keys each document on its object key and replaces it.
- **Summarise differently.** The summary is kept as chunk metadata rather than
  indexed in place of the text, so retrieval still searches the real content.
  Change the system prompt, or delete the step and the metadata line with it.
- **Report somewhere.** Replace the final Set step with Slack, email, or an HTTP
  request. The tally item is already the shape you want to send.
- **Use plain S3.** Swap `minio.read_object` for `tamtree.s3_get_object` — but
  that node emits only a binary ref, so you need a Code step to decode it before
  Split text, which is the whole reason the MinIO connector's read node exists.
