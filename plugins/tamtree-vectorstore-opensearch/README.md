# tamtree-vectorstore-opensearch

The [OpenSearch](https://opensearch.org) `VectorStoreAdapter` for Tamtree — the
**bring-your-own store with both halves of hybrid retrieval done properly**: HNSW
k-NN for meaning, and BM25 with real relevance scores for keywords. Every other
remote adapter has to fake one of the two.

It is also the worked reference for a **per-connection** adapter (D-K12). The
Qdrant plugin next door is configured once per process by environment variables;
this one is configured per workspace by a `vector_store_connections` row, which is
what lets one Tamtree instance serve two workspaces pointing at two different
clusters. If you are writing an adapter for a hosted vendor, copy this one.

## Install

```sh
pip install "tamtree-server[opensearch]"
```

Not in the default install. A stock Tamtree boots with pgvector only, which is
what keeps the microkernel claim (D10) literally true rather than aspirational.

## Configure

Nothing to set in the environment. In the studio, pick **OpenSearch** under
"Bring your own" when choosing where a knowledge base's vectors live, and fill in
the form the adapter's own manifest renders:

| Field | |
|---|---|
| **Endpoint** | `https://opensearch.internal:9200`, or an Amazon OpenSearch Service domain endpoint |
| **Authentication** | Username and password · API key header · AWS SigV4 · None |
| **Index prefix** | `tt` by default; indexes are `{prefix}_{workspace}_{kb}` |
| **CA certificate path** | PEM bundle that signed the cluster's certificate — a self-managed cluster is usually behind a private CA |
| **Verify the TLS certificate** | on by default; turn off for a test cluster only |

Then attach the credential matching the mode you chose. All three use credential
types Tamtree already ships — a Basic auth pair, an API key (with the optional
`header_name` if your proxy does not use `Authorization`), or the same
`aws_sigv4` credential the Bedrock model path uses. **Three auth modes, zero new
credential types**, which is the reuse-over-invention rule earning its keep.

**None** is for a cluster with the security plugin disabled — typically the local
Docker image run with `DISABLE_SECURITY_PLUGIN=true` over plain `http://`. Attach
no credential; none is sent. Anyone who can reach that endpoint can read every
index, so keep it to local and test clusters. `configure` takes
`--auth-mode none` and needs no `--admin-user` for it.

For AWS, the **region comes from the credential**, not from a field on this form:
it is a property of where the keys are valid, and splitting the two across two
forms is how a connection ends up signed for the wrong region.

**A self-managed cluster almost always needs one of the two TLS fields.** The
OpenSearch demo config generates a self-signed certificate, and a production
cluster is usually behind a private CA; without a bundle to trust, the connection
fails with `CERTIFICATE_VERIFY_FAILED`, which reads like a wrong endpoint rather
than a missing setting. Point **CA certificate path** at the bundle on the Tamtree
server. Amazon OpenSearch Service has a publicly trusted certificate and needs
neither field.

**Test connection** before saving. The probe reports the cluster name and version,
names an unsupported endpoint rather than letting it fail six steps later, and
tells you when the credential does not match the mode.

## What it does, and what it does not

| | |
|---|---|
| Dense search | native HNSW k-NN over a `knn_vector` field |
| Keyword search | **BM25, with real scores** — a `match` over an analyzed `text` field |
| Hybrid | the SDK base class's weighted RRF over the two lists, fused in-process |
| Metadata filters | `term` filters on both sub-queries; metadata strings are mapped to `keyword` |
| Neighbours / fetch by id | both supported (`NeighborSearchable`, `ChunkFetchable`) |
| Tenant isolation | one index per (workspace, kb), **plus** a `workspace_id`/`kb_id` filter on every query |

### Why hybrid is fused client-side

OpenSearch can fuse server-side, with a normalization-processor search pipeline.
This adapter deliberately does not use one, and that is not an oversight to be
tidied up later.

The α control a user actually turns is "Keywords ↔ Meaning", and its semantics
have to be **the same on every store**, or the retrieval-quality suite stops
meaning one thing and a workspace that moves from pgvector to OpenSearch gets
different results from the same setting. The base class's weighted RRF is what
guarantees that. A server-side pipeline would save a round trip — a real
optimization, worth doing one day behind a version gate — but it is not a
correctness upgrade, and adopting it would cost the platform-wide guarantee.

If you are the future contributor about to "fix" this: that is the trade you
would be making.

### Tenant isolation

Postgres RLS does not reach an external cluster, so isolation is carried twice.

First by **naming**: every knowledge base lives in its own index
`{prefix}_{workspace_id}_{kb_id}`. A caller scoped to workspace B who forges
workspace A's `kb_id` addresses `{prefix}_{B}_{kb_A}`, which was never created —
every read returns `[]`, and every write is a no-op because writes check the
index exists rather than letting OpenSearch auto-create one. (That default is
exactly how a forged id would otherwise become a real tenant with real data in
it.)

Second by **filtering**: every query also carries `term` filters on
`workspace_id` and `kb_id`. The naming alone would be enough; the filters cost
nothing and mean a hand-created index or a misconfigured alias is a miss rather
than a leak.

### Not supported in v1

- **OpenSearch Serverless** (`*.aoss.amazonaws.com`) — untested. The probe says so
  by endpoint shape rather than failing deep inside a k-NN mapping error.
- **Server-side hybrid pipelines** — see above; a later optimization, not a gap.
- **A local Compose OpenSearch profile** — scoped to v1.1, not part of this
  distribution.

### Two things the platform cannot express yet

Both are recorded because a connector that has to work around a contract is
telling you the contract is incomplete — which is worth more than the connector.
Neither is worked around here, and neither blocks the adapter.

1. **`ensure_collection` carries no distance metric.** Its signature is
   `(workspace_id, kb_id, dim)`, so a KB's `distance_metric` never reaches an
   external adapter — pgvector reads it from the database, which an external
   store must not do (and this plugin declares no `database` permission). So
   every index is created in the default cosine space, and the adapter declares
   `fixed_metric=True` so core refuses a metric change on a populated KB rather
   than letting the row claim one distance function while the cluster computes
   another. `space_type_for()` maps all three metrics and is tested on all three,
   ready for the day the contract carries one.
2. **`ExtensionManifest.credentials` has no conditional visibility.**
   `display_options.show` is a `ParamField` mechanism, and it is used here — the
   per-mode guidance under **Authentication** appears and disappears with the mode
   selected, with no frontend code. The credential *selectors* themselves cannot
   be conditioned the same way, so all three are offered and the user picks the
   one matching their mode. None is marked required (exactly one applies, and a
   connection carries a single credential); the adapter refuses at
   `for_connection` naming the missing field, and the probe surfaces that before
   anything is saved.

## Prepare a cluster, and prove it works

The adapter creates its own indexes, so there is very little to set up — but the
things that *are* cluster-side (a least-privilege credential, shards and replicas,
the k-NN plugin) ship as a tool:

```sh
python -m tamtree_vectorstore_opensearch.configure all \
    --url https://opensearch.internal:9200 \
    --admin-user admin --admin-password ... \
    --app-user tamtree --app-password ... \
    --ca-cert-path /etc/ssl/certs/internal-ca.pem
```

Three phases, failing earliest first:

- **check** — reachable, authenticated, k-NN plugin present, version reported,
  Serverless refused by endpoint shape.
- **provision** — an index template supplying shards and replicas for
  `{prefix}_*` (settings only, never mappings — the adapter owns those), plus a
  role scoped to that pattern and a user mapped to it.
- **verify** — the one that earns its keep. It builds the **real adapter** through
  `for_connection()` and runs the full round trip with the credential Tamtree will
  use: create, index, k-NN, BM25, hybrid, metadata filter, neighbours, fetch by
  id, delete. A missing permission surfaces as the operation that needed it.

Run `verify` on its own after any change to the cluster's security config. Use
`--dry-run` on `provision` to see what it would write, and `--replicas 0` on a
single-node cluster or every index sits yellow forever.

The role it grants is `cluster_monitor` + `cluster_composite_ops` at the cluster
level and `indices_all` on `{prefix}_*`. `cluster_composite_ops` looks optional and
is not: `_bulk` and `_mget` are cluster actions that fan out to indexes, so an
index-scoped grant alone refuses every write the adapter makes. The containment
here is the **pattern**, not the action list.

## Develop

```sh
uv run pytest plugins/tamtree-vectorstore-opensearch/tests -k "not conformance"  # no Docker
uv run pytest plugins/tamtree-vectorstore-opensearch/tests                       # needs Docker
```

The container suite runs a single-node OpenSearch and includes the SDK's own
`VectorStoreAdapterContract` — the family conformance suite, run from this
plugin's own `tests/` exactly as a third party would run it — plus the rest of
the shared matrix: dedup upsert, delete by document and by chunk, metadata
filters, neighbours, and `test_tenant_leakage_impossible`.

One test in there cannot be written for any other bring-your-own store:
`test_alpha_half_is_ranking_identical_to_unweighted_fusion` checks BC1's
ranking-equivalence property on a **remote** store, which needs a keyword list
that is genuinely ranked. On a store with filter-grade keyword search both sides
of that comparison come from the same arbitrary ordering, and the equality proves
nothing.
