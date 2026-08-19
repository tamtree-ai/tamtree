"""MinIO / S3-compatible object storage for Tamtree.

One distribution, three contributions, because they are one feature:

* **`NODES`** — `MinIO — List objects` and `MinIO — Read object`, the explicit
  path. List a prefix, read each object as text plus bytes, and drive the result
  into `Knowledge Chunk` → `Knowledge Upsert`, with or without a `Loop` node
  around it.
* **`MinioKnowledgeSource`** — the managed path. Point a knowledge base at a
  bucket and the platform handles discovery, per-object ingest, chunking,
  embedding and scheduled re-sync.
* **`MINIO_CREDENTIAL_TYPE`** — the credential shape both halves resolve, and
  the only one that actually asks for an endpoint URL.

See `README.md` for why each exists rather than reusing what ships built in.
"""

from tamtree_connector_minio.credentials import MINIO_CREDENTIAL_TYPE
from tamtree_connector_minio.nodes import (
    NODES,
    MinioListObjectsNode,
    MinioReadObjectNode,
)
from tamtree_connector_minio.source import MinioKnowledgeSource

__version__ = "0.1.0"

__all__ = [
    "MINIO_CREDENTIAL_TYPE",
    "NODES",
    "MinioKnowledgeSource",
    "MinioListObjectsNode",
    "MinioReadObjectNode",
]
