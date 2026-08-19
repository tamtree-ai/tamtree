"""boto3 plumbing shared by the nodes and the knowledge source.

Three things live here because both entry points need all three and neither is
allowed to reach into the other's module: building a client that actually works
against MinIO, validating the endpoint before connecting, and paginating a
listing properly.

**boto3 is synchronous.** Every call it makes must run under
`asyncio.to_thread`, and the client itself is built *inside* that thread —
constructing one does credential-chain and endpoint resolution work that has no
business on the event loop.
"""

from __future__ import annotations

import mimetypes
from collections.abc import Iterator
from typing import Any, Final
from urllib.parse import urlparse

__all__ = [
    "DEFAULT_REGION",
    "build_client",
    "endpoint_of",
    "guess_mime",
    "iter_objects",
    "normalise_etag",
    "object_uri",
]

DEFAULT_REGION: Final = "us-east-1"

# A page of `list_objects_v2` is 1000 keys; the paginator walks pages for us, so
# this is only the per-request size, never the total.
_PAGE_SIZE: Final = 1000


def endpoint_of(credential: dict[str, str]) -> str | None:
    """The configured endpoint, or `None` for AWS-native regional routing.

    `None` is the honest answer for a blank field rather than an error: the same
    credential shape serves AWS S3 proper, where the region picks the endpoint.
    """
    endpoint = (credential.get("endpoint_url") or "").strip()
    return endpoint or None


def endpoint_host_port(endpoint_url: str) -> tuple[str, int]:
    """`(host, port)` for an endpoint, for the egress check.

    Defaults the port from the scheme, because `validate_egress` policies are
    written against real ports and a `0` would compare against nothing.
    """
    parsed = urlparse(endpoint_url)
    default_port = 443 if parsed.scheme == "https" else 80
    return parsed.hostname or "", parsed.port or default_port


def build_client(credential: dict[str, str], endpoint_url: str | None) -> Any:
    """An S3 client for this credential. **Call inside `asyncio.to_thread`.**

    `addressing_style="path"` whenever an endpoint is set. botocore's `auto`
    default already resolves to path style for a custom endpoint, so this is
    belt-and-braces rather than a fix — but it is *stated* belt-and-braces: the
    alternative, virtual-host style, would address bucket `docs` as
    `http://docs.minio:9000`, a hostname no MinIO deployment answers to. Pinning
    it means a future botocore default cannot quietly break every connector.
    The platform's own object store pins it the same way.
    """
    import boto3  # type: ignore[import-untyped]
    from botocore.config import Config  # type: ignore[import-untyped]

    return boto3.client(
        "s3",
        aws_access_key_id=credential.get("access_key_id") or None,
        aws_secret_access_key=credential.get("secret_access_key") or None,
        region_name=credential.get("region") or DEFAULT_REGION,
        endpoint_url=endpoint_url,
        config=Config(
            retries={"max_attempts": 5, "mode": "standard"},
            s3={"addressing_style": "path"} if endpoint_url else {},
        ),
    )


def iter_objects(
    client: Any,
    bucket: str,
    prefix: str,
    *,
    limit: int,
) -> Iterator[dict[str, Any]]:
    """Every object under `prefix`, across pages, up to `limit`.

    A single `list_objects_v2` returns at most 1000 keys and says so only via a
    truncation flag most callers ignore — a bucket with 1001 documents indexes
    1000 of them and reports success. The paginator is the fix, and it is the
    reason this connector does not simply call the built-in S3 list node.

    Keys are yielded in the order the store returns them, which for S3 and MinIO
    is lexicographic; callers that need determinism across re-runs should still
    sort, because that ordering is a property of today's implementations rather
    than of the API.
    """
    paginator = client.get_paginator("list_objects_v2")
    seen = 0
    for page in paginator.paginate(
        Bucket=bucket,
        Prefix=prefix,
        PaginationConfig={"PageSize": _PAGE_SIZE},
    ):
        for obj in page.get("Contents", []):
            # A "directory placeholder" — a zero-byte key ending in `/`, which
            # some clients create to make an empty prefix visible. It is not a
            # document and parsing it would produce an empty chunk.
            if str(obj.get("Key", "")).endswith("/"):
                continue
            yield obj
            seen += 1
            if seen >= limit:
                return


def normalise_etag(raw: object) -> str:
    """An ETag without the quotes S3 wraps it in.

    Treat the result as a **change hint, never an identity**: a multipart upload
    produces `<md5-of-parts>-<n>`, which is not the MD5 of the content, so two
    stores holding identical bytes can disagree. Good enough to skip a re-fetch,
    never good enough to claim two objects are the same.
    """
    return str(raw or "").strip('"')


def guess_mime(key: str) -> str:
    """The MIME type implied by a key's extension.

    S3 stores a `ContentType` per object, but a listing does not return it, and
    fetching every object to learn its type is the download-during-discovery
    mistake this connector exists to avoid. The extension is what a listing has.
    """
    guessed, _ = mimetypes.guess_type(key)
    return guessed or "application/octet-stream"


def object_uri(bucket: str, key: str) -> str:
    """The stable identity of an object, and the `uri` a document is keyed on."""
    return f"s3://{bucket}/{key}"
