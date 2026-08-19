# tamtree-connector-minio

MinIO — and any S3-compatible object store — as a document source for Tamtree.

One distribution, three contributions, because they are one feature:

| | Entry point | What it gives you |
|---|---|---|
| **Nodes** | `tamtree.nodes` | `MinIO — List objects`, `MinIO — Read object`. The explicit path: a flow you can see, loop over and step through. |
| **Knowledge source** | `tamtree.knowledge_sources` | `MinIO / S3-compatible bucket`. The managed path: point a knowledge base at a bucket and forget about it. |
| **Credential type** | `tamtree.credential_types` | `minio` — access key, secret, region, and (the point) an **endpoint URL**. |

It touches nothing in the Tamtree monorepo. No core edits, no frontend work, no
registration lists — it is a plain wheel that the plugin registry discovers by
entry point at boot.

---

## The two routes

### 1. In a workflow

```
Manual Trigger
  → MinIO — List objects        (bucket: docs, prefix: handbook/, extensions: md,pdf)
  → Loop  (for_each, batch 1)
       └── body: MinIO — Read object   (key: {{ $json.key }})
                 → Knowledge Chunk
                 → Knowledge Upsert
```

The Loop node is **optional**. Tamtree's engine is item-based: `List objects`
emits one item per object, and `Read object` runs once per item all by itself.
The fan-out is the default, not a feature. Reach for `Loop` when you want what
it actually buys — per-object failure isolation (`on_item_error: skip` routes
the failures to a `failed` port), per-pass retry, and visible progress on a long
bucket — not to make the iteration happen.

### 2. As a knowledge base source

Knowledge base → Add source → **MinIO / S3-compatible bucket**, pick a
credential, name a bucket. That is the whole setup. The platform then handles
discovery, per-object ingest, chunking, embedding, upsert, change detection and
a scheduled re-sync, none of which a workflow does for you.

**Choose the source** for a bucket that is a corpus — a handbook, a policy
archive, a docs mirror — where you want it to stay indexed. **Choose the nodes**
when the objects are a step in something larger, or when you want to transform,
filter or branch on them before they land.

---

## Why this exists rather than the built-in `tamtree.s3_*` nodes

Tamtree ships `s3_list_objects`, `s3_get_object` and `s3_put_object`, and they
even read an `endpoint_url` off the credential. Three things stop them from
indexing a bucket:

1. **`s3_list_objects` does not paginate.** It issues one `list_objects_v2` and
   clamps `max_keys` to 1000, which is also the API's per-page maximum. Object
   1001 does not exist as far as a flow is concerned, and nothing reports the
   truncation. This connector uses a paginator.
2. **`s3_get_object` emits only a binary ref, and `knowledge_chunk` reads
   `text`.** Nothing in the built-in node set converts bytes to text, so the
   pipeline needs a Code node in the middle. `MinIO — Read object` emits both:
   `text` in the item JSON for the chunker, and the raw bytes as a binary
   attachment for Save Asset or the media nodes.
3. **The `aws_s3` credential type has no `endpoint_url` field.** The nodes read
   one; the form cannot collect one. A MinIO endpoint is literally unenterable
   through the UI today.

(1) and (3) are worth fixing in core too — see **Platform notes** below. They
are reported rather than patched from here: a plugin does not edit `packages/*`.

---

## Install

```bash
pip install tamtree-connector-minio
```

Then allow it, if the instance restricts plugins:

```bash
TAMTREE_PLUGINS_ALLOWED=...,tamtree-connector-minio
```

Code plugins load only from packages installed at boot — there is no runtime
install. On a self-hosted instance that means the image; on a dev instance,
point `TAMTREE_DEV_PLUGINS_DIR` at the directory holding this one:

```bash
TAMTREE_DEV_PLUGINS_DIR=~/sites/tamtree-plugins docker compose --profile minio up
```

A production boot refuses that variable, deliberately.

### Credential

Create one of type **MinIO / S3-compatible**:

| field | example | |
|---|---|---|
| Endpoint URL | `http://minio:9000` | Required. Blank only for AWS S3 proper. |
| Access key | `minioadmin` | |
| Secret key | `minioadmin` | Stored encrypted; never read back. |
| Region | `us-east-1` | Optional. |

---

## Notes for anyone reading the code

**Path-style addressing is pinned, not defaulted.** `client.build_client` sets
`addressing_style="path"` whenever an endpoint is configured. botocore's `auto`
default already lands on path style for a custom endpoint — verified, and it is
why the built-in S3 nodes reach MinIO despite not setting it — so this is
insurance rather than a fix: virtual-host style would address bucket `docs` as
`http://docs.minio:9000`, which no MinIO deployment answers to, and pinning it
means a future botocore default cannot quietly break the connector. The
platform's own object store pins it the same way.

**Discovery does not download.** A discovery pass emits one *discovered* child
per key — `content_ref=None`, `source_kind="minio"`, and the key, ETag and
`credential_id` in `source_config`. The bytes are fetched later, per child, so
each object gets its own status row, its own content hash and its own place in
the sync sweep. Downloading during enumeration would still index correctly and
would still pass most tests, which is exactly why `test_discovery_emits_one_
child_per_object_and_downloads_nothing` asserts on `store.get_calls == []`.

**ETag is a change hint, never an identity.** A multipart upload produces
`<md5-of-parts>-<n>`, which is not the MD5 of the content — two stores holding
identical bytes can disagree. Good enough to skip a re-fetch; never good enough
to claim two objects are the same. `content_hash` stays authoritative.

**Pruning is free, and it is why every pass emits every live key.** The platform
removes children whose URIs the latest discovery did not emit. The source tracks
no deletions of its own.

**Discovery emits in sorted key order.** The parent document's content hash
folds these URIs, so an order that depended on how the store happened to return
keys would move the hash and re-ingest a bucket nothing had changed in.

**A blank MIME allowlist means "everything readable", not "everything".** A
discovered PNG becomes a child that ingests to an empty document — a `ready`,
searchable-looking row with nothing in it. Skipping it is the better failure and
the honest one.

### Egress, precisely

boto3 does not go through `SafeHttpClient`, so the egress policy never sees
these requests. That is a property of using a vendor SDK, not a gap in this
plugin, and it is why `tamtree-plugin.toml` declares **no `egress_allowlist`** —
the endpoint is user-configured, which is the entire point of an
S3-*compatible* connector, so a fixed list would be wrong rather than merely
strict.

The controls are therefore credential gating and the declared `network`
permission — plus, on the node path only, an explicit `ctx.validate_egress(host,
port)` before connecting. Without it a user who can create a credential could
point `endpoint_url` at `169.254.169.254` and reach the instance metadata
service. `IngestContext` offers no equivalent, so the source path relies on the
first two. The asymmetry is real and stated rather than implied.

---

## Development

```bash
pip install -e '.[testing]'
pytest                                      # 48 tests, no network, no MinIO needed
mypy --strict tamtree_connector_minio
ruff format --check . && ruff check .
```

Or, without installing, against a Tamtree checkout's venv:

```bash
PYTHONPATH=. ~/sites/tamtree/.venv/bin/python -m pytest
```

`tests/conftest.py` holds `FakeS3`, an in-memory bucket that answers
`list_objects_v2` (paginated), `get_object` and `head_bucket`. `build_client` is
monkeypatched to return it, so no test knows whether it is exercising a node or
the source.

`tests/test_registration.py` is the one worth reading first: it runs a real
`PluginRegistry.discover()` against synthesised entry points, which is where
every boot-time mistake surfaces — a manifest in the wrong directory, a `kinds`
list missing an entry, a class whose `name` disagrees with its manifest.

---

## Platform notes

Three things found while building this, none of them blocking, all worth fixing
upstream. (1) and (2) are verified against a live MinIO, not read off the
source: a bucket holding 1205 objects under one prefix listed as exactly 1000
through the built-in node, with no error and no warning.

1. **`aws_s3` reads an `endpoint_url` it does not declare.** The built-in S3
   nodes support a custom endpoint in code and the credential form cannot
   collect one. Adding the field to `CREDENTIAL_TYPES["aws_s3"]` would make the
   shipped nodes work against MinIO.
2. **`tamtree.s3_list_objects` silently truncates at 1000 objects.** It should
   paginate, or say that it did not.
3. **`NodeConfigurationError` is not re-exported by `tamtree_plugin_sdk`.** It
   is the documented way for a node to mark a failure non-retryable, so a plugin
   author needs it — but the facade omits it, forcing an import from
   `tamtree_sdk`. Harmless (the facade guarantees identical objects, and
   `tamtree-plugin-sdk` depends on `tamtree-sdk`) but it contradicts "import
   from `tamtree_plugin_sdk`, never `tamtree_sdk`".

A fourth was suspected and disproved: the built-in nodes do not pin path-style
addressing, but botocore's `auto` default already lands there for a custom
endpoint, so they reach MinIO fine. Worth recording because it is the obvious
thing to assume and it is wrong.
