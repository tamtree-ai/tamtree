"""`MinioKnowledgeSource` — a bucket as a managed knowledge base source.

The managed counterpart to `nodes.py`. Point a knowledge base at a bucket and
the platform does the rest: chunking, embedding, upsert, change detection and a
scheduled re-sync, none of which a workflow would do for you.

**One registered kind, two behaviours**, the shape `local_volume` established:

* **no `key` in the config → discovery.** Page the prefix and emit one *child*
  document per object with **no `content_ref`** — the key, not the bytes. Each
  child then becomes an ordinary document with its own status row, its own
  content hash and its own place in the sync sweep.
* **a `key` in the config → fetch.** Download that one object and yield it.
  This is what those children come back as.

Downloading during discovery is the tempting shape and the wrong one: a bucket
can be terabytes, enumerating it must not read it, and doing so forfeits the
per-object status rows the ingest-progress UI reads. The discovered-document
shape exists precisely so this is expressible.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import Any, ClassVar

from tamtree_plugin_sdk import (
    ExtensionManifest,
    IngestContext,
    SourceDocument,
)

from tamtree_connector_minio.client import (
    build_client,
    endpoint_of,
    guess_mime,
    iter_objects,
    normalise_etag,
    object_uri,
)
from tamtree_connector_minio.extract import is_extractable

__all__ = ["MinioKnowledgeSource"]

CREDENTIAL_TYPE = "minio"

# Discovery is bounded for the same reason the list node is: a mistyped prefix
# should cost a warning, not a million pending document rows.
MAX_DISCOVERED_OBJECTS = 10_000

DEFAULT_MIME_ALLOWLIST = "text/plain, text/markdown, text/html, application/pdf, application/json"


def _mime_allowlist(raw: object) -> frozenset[str]:
    """The configured MIME allowlist, or empty for "every type we can read"."""
    text = str(raw or "").strip()
    if not text:
        return frozenset()
    return frozenset(part.strip().lower() for part in text.split(",") if part.strip())


def _wanted(mime_type: str, allowlist: frozenset[str]) -> bool:
    """Whether an object should become a document.

    A blank allowlist does **not** mean "everything": it means every type this
    connector can turn into text. Emitting a PNG would create a child that
    ingests to an empty document — a `ready` row with nothing searchable in it,
    which is worse than not indexing it, because it looks like it worked.
    """
    if allowlist:
        return mime_type in allowlist
    return is_extractable(mime_type)


class MinioKnowledgeSource:
    """Index the objects of a MinIO / S3-compatible bucket."""

    # The registered kind. `emit_child` refuses a discovered child whose
    # `source_kind` this workspace does not serve, so this string is also the
    # routing key for every child discovery creates.
    kind: ClassVar[str] = "minio"
    name: ClassVar[str] = "minio"

    # This *is* the add-source form. Every field the UI renders comes from here,
    # so there is no frontend work in this connector at all — and if writing
    # React starts to feel necessary, the manifest is what is wrong. Declared as
    # a plain class attribute because it is read reflectively, never as a
    # Protocol member.
    manifest: ClassVar[ExtensionManifest] = ExtensionManifest.model_validate(
        {
            "name": "minio",
            "display_name": "MinIO / S3-compatible bucket",
            "description": (
                "Index documents from a MinIO, Cloudflare R2, Ceph or Amazon S3 bucket. "
                "Objects are discovered without being downloaded, then fetched one at a time."
            ),
            "tier": "code",
            "group_label": "Bring your own",
            "badges": ["incremental sync", "no download on discovery"],
            "credentials": [{"type": CREDENTIAL_TYPE, "required": True}],
            "supports_probe": True,
            "params": [
                {"name": "bucket", "label": "Bucket", "type": "string", "required": True},
                {
                    "name": "prefix",
                    "label": "Key prefix",
                    "type": "string",
                    "default": "",
                    "description": "Only index objects under this prefix, e.g. handbook/.",
                },
                {
                    "name": "mime_allowlist",
                    "label": "Only these file types",
                    "type": "string",
                    "default": DEFAULT_MIME_ALLOWLIST,
                    "description": (
                        "Comma-separated MIME types. Blank indexes every object this "
                        "connector can extract text from, and skips images, archives "
                        "and other opaque types."
                    ),
                },
                {
                    "name": "key",
                    "label": "Object key",
                    "type": "string",
                    "required": False,
                    "description": (
                        "Set automatically on each discovered object. Leave blank on the "
                        "bucket itself — a blank key is what makes this a discovery pass."
                    ),
                },
            ],
        }
    )

    # -- create-time validation ------------------------------------------------

    def validate_config(self, config: dict[str, Any]) -> None:
        """Refuse an unusable source at create time.

        Called reflectively by the documents API — core asks "can you check
        this?" rather than knowing which kinds have buckets. Without it the
        refusal still happens, but half an hour later inside a sweep, on a row
        the user has stopped looking at.
        """
        if not str(config.get("bucket") or "").strip():
            raise ValueError("a bucket name is required")
        if not str(config.get("credential_id") or "").strip():
            raise ValueError(
                "this source authenticates, but no credential is bound. Select a "
                f"credential of type {CREDENTIAL_TYPE!r}."
            )

    # -- probe -----------------------------------------------------------------

    async def probe(self, config: dict[str, Any], *, credential: dict[str, str]) -> dict[str, Any]:
        """Check the bucket is reachable and readable with this credential.

        Backs `supports_probe=True`, which the registry refuses without a
        callable `probe`. Cheap by design — `head_bucket` reads no objects, so
        probing a 10 TB archive costs one request.
        """
        bucket = str(config.get("bucket") or "").strip()
        endpoint_url = endpoint_of(credential)

        def _head() -> None:
            client = build_client(credential, endpoint_url)
            client.head_bucket(Bucket=bucket)

        try:
            await asyncio.to_thread(_head)
        except Exception as error:  # noqa: BLE001 — the message is the payload
            return {"ok": False, "detail": f"cannot read bucket {bucket!r}: {error}"}
        return {"ok": True, "detail": f"bucket {bucket!r} is readable"}

    # -- ingest ----------------------------------------------------------------

    async def fetch(
        self, config: dict[str, Any], ctx: IngestContext
    ) -> AsyncIterator[SourceDocument]:
        bucket = str(config.get("bucket") or "").strip()
        if not bucket:
            raise ValueError("a bucket name is required")

        # `credential_id` travels in the document's own config — that is where
        # the binding a user made actually lives. It must be copied onto every
        # discovered child, or the per-child fetch has nothing to authenticate
        # with and fails on a row nobody configured.
        credential_id = str(config.get("credential_id") or "").strip()
        if not credential_id:
            raise ValueError(
                "this source authenticates, but the document's config binds no "
                f"`credential_id`. Set one to a credential of type {CREDENTIAL_TYPE!r}."
            )
        credential = await ctx.credential(credential_id)
        endpoint_url = endpoint_of(credential)
        # No `validate_egress` here: `IngestContext` does not offer one, and
        # boto3 never went through the egress policy in the first place. The
        # controls on this path are credential gating and the declared `network`
        # permission — stated rather than implied, because the node path *does*
        # get an egress check and the asymmetry is otherwise surprising.

        key = str(config.get("key") or "").strip()
        if key:
            return await self._fetch_one(bucket, key, credential, endpoint_url, ctx)

        await self._discover(bucket, config, credential, endpoint_url, credential_id, ctx)
        return _no_documents()

    async def _discover(
        self,
        bucket: str,
        config: dict[str, Any],
        credential: dict[str, str],
        endpoint_url: str | None,
        credential_id: str,
        ctx: IngestContext,
    ) -> None:
        prefix = str(config.get("prefix") or "")
        allowlist = _mime_allowlist(config.get("mime_allowlist"))
        await ctx.report_stage("discovering")

        def _list() -> list[dict[str, Any]]:
            client = build_client(credential, endpoint_url)
            return list(iter_objects(client, bucket, prefix, limit=MAX_DISCOVERED_OBJECTS))

        objects = await asyncio.to_thread(_list)

        skipped = 0
        # Sorted so a re-discovery emits in the same order every time. The
        # parent's content hash folds these URIs, and a hash that moved because
        # the store returned keys in a different order would re-ingest a bucket
        # nothing had changed in.
        for obj in sorted(objects, key=lambda o: str(o.get("Key", ""))):
            object_key = str(obj.get("Key", ""))
            mime_type = guess_mime(object_key)
            if not _wanted(mime_type, allowlist):
                skipped += 1
                continue

            await ctx.emit_child(
                SourceDocument(
                    uri=object_uri(bucket, object_key),
                    mime_type=mime_type,
                    # The discovered shape: the source knows this object exists
                    # and has deliberately not read it.
                    content_ref=None,
                    source_kind=self.kind,
                    source_config={
                        "bucket": bucket,
                        "key": object_key,
                        "credential_id": credential_id,
                        # A change *hint* the per-child ingest can compare
                        # against, never an identity: a multipart upload's ETag
                        # is an MD5 of part MD5s, not of the content.
                        "etag": normalise_etag(obj.get("ETag")),
                    },
                    metadata={
                        "bucket": bucket,
                        "key": object_key,
                        "size_bytes": obj.get("Size"),
                    },
                )
            )

        # `warn` is synchronous and non-raising by contract, and the message it
        # records is rewritten each ingest rather than appended to — so the two
        # advisories go out as one call rather than one overwriting the other.
        notes: list[str] = []
        if skipped:
            notes.append(
                f"skipped {skipped} object(s) whose type is not in this source's allowlist"
            )
        if len(objects) >= MAX_DISCOVERED_OBJECTS:
            notes.append(
                f"stopped after {MAX_DISCOVERED_OBJECTS:,} objects — narrow the prefix "
                "to index the rest"
            )
        if notes:
            ctx.warn("; ".join(notes))
        # Emitting every live key each pass is also what drives pruning: the
        # platform removes children whose URIs this pass did not emit, so a
        # deleted object leaves the knowledge base on the next sync without any
        # delete-tracking of our own.

    async def _fetch_one(
        self,
        bucket: str,
        key: str,
        credential: dict[str, str],
        endpoint_url: str | None,
        ctx: IngestContext,
    ) -> AsyncIterator[SourceDocument]:
        await ctx.report_stage("fetching")

        def _download() -> tuple[bytes, str, str, Any]:
            client = build_client(credential, endpoint_url)
            response = client.get_object(Bucket=bucket, Key=key)
            data: bytes = response["Body"].read()
            content_type = str(response.get("ContentType") or "").strip()
            return (
                data,
                content_type,
                normalise_etag(response.get("ETag")),
                response.get("LastModified"),
            )

        data, content_type, etag, last_modified = await asyncio.to_thread(_download)

        mime_type = content_type
        if not mime_type or mime_type.endswith("octet-stream"):
            mime_type = guess_mime(key)

        content_ref = await ctx.put_object(data, mime_type)

        async def _one() -> AsyncIterator[SourceDocument]:
            yield SourceDocument(
                uri=object_uri(bucket, key),
                mime_type=mime_type,
                content_ref=content_ref,
                metadata={
                    "bucket": bucket,
                    "key": key,
                    "etag": etag,
                    "size_bytes": len(data),
                    "last_modified": (
                        last_modified.isoformat() if last_modified is not None else None
                    ),
                },
            )

        return _one()


async def _no_documents() -> AsyncIterator[SourceDocument]:
    """A discovery pass yields nothing: the children are the result."""
    return
    yield  # pragma: no cover — unreachable, and what makes this a generator
