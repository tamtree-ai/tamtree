"""A stub S3 client, and the seam that lets a test substitute one.

`botocore.stub.Stubber` is the orthodox way to test boto3, but it wants every
call queued in order with an exact parameter match — which for a paginator over
three pages is more scaffolding than the code under test. What these tests
actually need is a bucket: a dict of key to bytes that answers `list_objects_v2`
(paginated), `get_object` and `head_bucket` the way a real store would.

So `FakeS3` is that, and `build_client` is monkeypatched to return it. The
substitution point is deliberately `client.build_client` — the one function both
the nodes and the source route through — so a test never has to know which of
them is talking to the store.
"""

from __future__ import annotations

import datetime as dt
import hashlib
from typing import Any

import pytest


class NoSuchKey(Exception):
    """Stands in for `botocore.exceptions.ClientError` on a missing key."""


class FakeS3:
    """An in-memory S3-compatible store, one bucket deep."""

    def __init__(
        self,
        objects: dict[str, bytes] | None = None,
        *,
        content_types: dict[str, str] | None = None,
        etags: dict[str, str] | None = None,
        page_size: int = 1000,
    ) -> None:
        self.objects = dict(objects or {})
        self.content_types = dict(content_types or {})
        # Overridable so a test can pin a multipart-shaped ETag (`...-3`).
        self.etags = dict(etags or {})
        self.page_size = page_size
        # What was asked of the store, for assertions about *not* fetching.
        self.list_calls: list[dict[str, Any]] = []
        self.get_calls: list[str] = []
        self.head_calls: list[str] = []
        self.missing_bucket = False

    # -- helpers ---------------------------------------------------------------

    def etag_for(self, key: str) -> str:
        if key in self.etags:
            return self.etags[key]
        return hashlib.md5(self.objects[key]).hexdigest()  # noqa: S324 — S3 semantics

    def _entry(self, key: str) -> dict[str, Any]:
        return {
            "Key": key,
            "Size": len(self.objects[key]),
            "ETag": f'"{self.etag_for(key)}"',
            "LastModified": dt.datetime(2026, 8, 8, 12, 0, tzinfo=dt.timezone.utc),
        }

    # -- the boto3 surface these two modules use -------------------------------

    def get_paginator(self, operation: str) -> "FakePaginator":
        assert operation == "list_objects_v2"
        return FakePaginator(self)

    def get_object(self, *, Bucket: str, Key: str) -> dict[str, Any]:  # noqa: N803 — boto3 casing
        self.get_calls.append(Key)
        if Key not in self.objects:
            raise NoSuchKey(f"no such key: {Key}")
        data = self.objects[Key]
        return {
            "Body": _Body(data),
            "ContentLength": len(data),
            "ContentType": self.content_types.get(Key, ""),
            "ETag": f'"{self.etag_for(Key)}"',
            "LastModified": dt.datetime(2026, 8, 8, 12, 0, tzinfo=dt.timezone.utc),
        }

    def head_bucket(self, *, Bucket: str) -> dict[str, Any]:  # noqa: N803 — boto3 casing
        self.head_calls.append(Bucket)
        if self.missing_bucket:
            raise NoSuchKey(f"no such bucket: {Bucket}")
        return {}


class FakePaginator:
    def __init__(self, store: FakeS3) -> None:
        self._store = store

    def paginate(
        self,
        *,
        Bucket: str,  # noqa: N803 — boto3 casing
        Prefix: str = "",  # noqa: N803
        PaginationConfig: dict[str, Any] | None = None,  # noqa: N803
    ) -> Any:
        self._store.list_calls.append({"Bucket": Bucket, "Prefix": Prefix})
        keys = sorted(k for k in self._store.objects if k.startswith(Prefix))
        size = self._store.page_size
        # At least one page, so an empty prefix still yields a well-formed
        # response rather than nothing at all.
        for start in range(0, max(len(keys), 1), size):
            yield {"Contents": [self._store._entry(k) for k in keys[start : start + size]]}


class _Body:
    def __init__(self, data: bytes) -> None:
        self._data = data

    def read(self) -> bytes:
        return self._data


@pytest.fixture
def store() -> FakeS3:
    """A bucket holding one of each type this connector cares about."""
    return FakeS3(
        {
            "docs/handbook.md": b"# Handbook\n\nOnboarding lives here.",
            "docs/notes.txt": b"plain text notes",
            "docs/page.html": b"<html><body><h1>Title</h1><script>x=1</script><p>Body.</p></body></html>",
            "docs/logo.png": b"\x89PNG\r\n\x1a\n binary bytes",
            "other/ignored.md": b"outside the prefix",
        }
    )


@pytest.fixture
def patched_client(monkeypatch: pytest.MonkeyPatch, store: FakeS3) -> FakeS3:
    """Route every `build_client` call in the package to the fake store."""
    from tamtree_connector_minio import client, nodes, source

    def _build(credential: dict[str, str], endpoint_url: str | None) -> FakeS3:
        store.last_credential = credential  # type: ignore[attr-defined]
        store.last_endpoint = endpoint_url  # type: ignore[attr-defined]
        return store

    # Patched at each import site as well as the definition, because both modules
    # bind the name at import time.
    monkeypatch.setattr(client, "build_client", _build)
    monkeypatch.setattr(nodes, "build_client", _build)
    monkeypatch.setattr(source, "build_client", _build)
    return store


# `localhost` rather than a service name: the egress check resolves the host for
# real, so an unresolvable endpoint fails these tests for a reason that has
# nothing to do with the connector.
CREDENTIAL: dict[str, str] = {
    "endpoint_url": "http://localhost:9000",
    "access_key_id": "minioadmin",
    "secret_access_key": "minioadmin",
    "region": "us-east-1",
}
