# tamtree-embeddings-fastembed

In-process embeddings for Tamtree, via [fastembed](https://github.com/qdrant/fastembed).

```sh
pip install "tamtree-server[fastembed]"
```

## What it is, and when you'd want it

Almost every embedding model Tamtree can use is a **model profile**: a provider,
a model name and an endpoint, configured in the UI with no code at all. That path
covers every hosted embedding API and it is the one you should reach for first.

This plugin exists for the case that path cannot express — a model with **no
endpoint**. It loads a small ONNX model into the worker process and embeds text
on the machine Tamtree is already running on. So:

- **Nothing leaves the machine.** No API key, no network call, no third party.
- **No per-token cost.** The trade is CPU time, which shows up as a slower
  ingest on a large knowledge base.
- **384 dimensions** (`BAAI/bge-small-en-v1.5`) — inside the width set pgvector
  keeps an HNSW index for, so a knowledge base indexed with it stays fast to
  search.

Once installed it appears in a knowledge base's **Embedding model** picker under
"Built-in", beside your model profiles. Nothing else has to be configured.

## Configuration

| Setting | Default | What it does |
|---|---|---|
| `TAMTREE_PLUGIN_TAMTREE_EMBEDDINGS_FASTEMBED_CACHE` | fastembed's own | Where the downloaded model is kept. |

The key is namespaced to this plugin and resolved from the process environment —
it is **not** a Tamtree setting, and adding one would not work. The doubled
`TAMTREE_` is not a typo: the prefix is derived from the distribution name.

The first embed downloads the model (~130 MB). Point the cache at a persistent
volume if your workers are ephemeral, or that download happens on every boot.

## Permissions

None. The model runs in-process, so there is no service to reach, no credential
to read and no table to touch — which you can verify from `tamtree-plugin.toml`
in one line, and which is the reason this makes a reasonable first plugin to
read.

## Switching an existing knowledge base to it

Changing a knowledge base's embedding model invalidates its vectors: the ones
already stored were produced by a different model and mean nothing to this one.
Tamtree refuses the mismatch rather than returning quiet nonsense (the drift
guard, P3.4), so the sequence is: change the model, then **Re-index**.

## Tests

`uv run pytest plugins/tamtree-embeddings-fastembed` covers registration, the
declared width and the absent-extra path without touching the network. The SDK
conformance suite runs the real model and is gated:

```sh
TAMTREE_LOCAL_MODEL=1 uv run pytest plugins/tamtree-embeddings-fastembed
```
