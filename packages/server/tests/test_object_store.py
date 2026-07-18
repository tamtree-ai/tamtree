"""§18.1 object-store composition + the S3 backend (WS8).

`build_object_store` dispatch (incl. the A5 multi-node `file://` refusal) and
`S3ObjectStore` glue against an in-memory fake modelling the S3 API surface we
use (put/get/list-paginate/delete) — deterministic, no Docker, no network.
"""

from __future__ import annotations

from typing import Any

import pytest
from tamtree_engine import FileObjectStore
from tamtree_server.objectstore import build_object_store
from tamtree_server.s3store import S3ObjectStore

# ---- build_object_store dispatch -------------------------------------------


def test_file_url_builds_file_store(tmp_path: Any) -> None:
    store = build_object_store(f"file://{tmp_path}")
    assert isinstance(store, FileObjectStore)


def test_file_url_refused_in_multi_node() -> None:
    # A5: a shared local volume can't back pods on different nodes.
    with pytest.raises(ValueError, match="multi-node"):
        build_object_store("file:///data/objects", multi_node=True)


def test_s3_url_builds_s3_store() -> None:
    store = build_object_store(
        "s3://tamtree-objects/tenant-a",
        multi_node=True,
        s3_endpoint_url="http://minio:9000",
        s3_region="us-east-1",
    )
    assert isinstance(store, S3ObjectStore)
    assert store._bucket == "tamtree-objects"
    assert store._prefix == "tenant-a"


def test_unknown_scheme_rejected() -> None:
    with pytest.raises(ValueError, match="unsupported object store URL"):
        build_object_store("gs://bucket/prefix")


def test_from_url_rejects_malformed() -> None:
    with pytest.raises(ValueError, match="invalid s3 object store URL"):
        S3ObjectStore.from_url("s3://")


# ---- S3ObjectStore glue against a fake client ------------------------------


class _NoSuchKey(Exception):
    pass


class _FakeExceptions:
    NoSuchKey = _NoSuchKey


class _FakeBody:
    def __init__(self, data: bytes) -> None:
        self._data = data
        self._pos = 0

    def read(self, size: int = -1) -> bytes:
        # Whole-object read (get_bytes) when size<0; a bounded chunk (stream).
        if size is None or size < 0:
            chunk, self._pos = self._data[self._pos :], len(self._data)
            return chunk
        chunk = self._data[self._pos : self._pos + size]
        self._pos += len(chunk)
        return chunk

    def close(self) -> None:
        pass


class _FakePaginator:
    def __init__(self, store: dict[str, bytes]) -> None:
        self._store = store

    def paginate(self, *, Bucket: str, Prefix: str) -> Any:
        keys = sorted(k for k in self._store if k.startswith(Prefix))
        # Yield in pages of 2 so pagination + batching are actually exercised.
        for i in range(0, len(keys), 2):
            yield {"Contents": [{"Key": k} for k in keys[i : i + 2]]}


class FakeS3Client:
    """In-memory S3 modelling only the calls S3ObjectStore makes."""

    def __init__(self) -> None:
        self.store: dict[str, bytes] = {}
        self.exceptions = _FakeExceptions()

    def put_object(self, *, Bucket: str, Key: str, Body: bytes) -> None:
        self.store[Key] = Body

    def get_object(self, *, Bucket: str, Key: str) -> Any:
        if Key not in self.store:
            raise self.exceptions.NoSuchKey()
        return {"Body": _FakeBody(self.store[Key])}

    def get_paginator(self, name: str) -> _FakePaginator:
        assert name == "list_objects_v2"
        return _FakePaginator(self.store)

    def delete_objects(self, *, Bucket: str, Delete: dict[str, Any]) -> None:
        for obj in Delete["Objects"]:
            self.store.pop(obj["Key"], None)


def _store(prefix: str = "") -> tuple[S3ObjectStore, FakeS3Client]:
    client = FakeS3Client()
    return S3ObjectStore(client, bucket="b", prefix=prefix), client


async def test_json_roundtrip_and_missing() -> None:
    store, client = _store()
    assert await store.get_json("ws/w1/runs/r1/input") is None
    await store.put_json("ws/w1/runs/r1/input", {"main": [1, 2]})
    assert await store.get_json("ws/w1/runs/r1/input") == {"main": [1, 2]}
    # The .json suffix channel keeps JSON and bytes from colliding on one key.
    assert "ws/w1/runs/r1/input.json" in client.store


async def test_bytes_roundtrip_and_missing() -> None:
    store, client = _store()
    assert await store.get_bytes("ws/w1/binary/b1") is None
    await store.put_bytes("ws/w1/binary/b1", b"\x00\x01\x02")
    assert await store.get_bytes("ws/w1/binary/b1") == b"\x00\x01\x02"
    assert "ws/w1/binary/b1.bin" in client.store


async def test_stream_bytes_reassembles_and_missing() -> None:
    # R4: the streaming download path returns the bytes and yields nothing for
    # a missing object (mirrors get_bytes → None).
    store, _ = _store()
    payload = b"stream-me" * 500
    await store.put_bytes("ws/w1/binary/big", payload)
    chunks = [chunk async for chunk in store.stream_bytes("ws/w1/binary/big")]
    assert b"".join(chunks) == payload
    assert [chunk async for chunk in store.stream_bytes("ws/w1/binary/none")] == []


async def test_url_prefix_namespaces_keys() -> None:
    store, client = _store(prefix="tenant-a")
    await store.put_json("ws/w1/runs/r1/out", {"ok": True})
    assert "tenant-a/ws/w1/runs/r1/out.json" in client.store
    assert await store.get_json("ws/w1/runs/r1/out") == {"ok": True}


async def test_delete_prefix_removes_both_channels() -> None:
    store, _ = _store()
    await store.put_json("ws/w1/runs/r1/input", {"a": 1})
    await store.put_bytes("ws/w1/runs/r1/blob", b"x")
    await store.put_json("ws/w1/runs/r2/input", {"b": 2})  # sibling run, untouched
    await store.delete_prefix("ws/w1/runs/r1")
    assert await store.get_json("ws/w1/runs/r1/input") is None
    assert await store.get_bytes("ws/w1/runs/r1/blob") is None
    assert await store.get_json("ws/w1/runs/r2/input") == {"b": 2}


async def test_delete_prefix_paginates_and_batches() -> None:
    store, client = _store()
    for i in range(5):
        await store.put_json(f"ws/w1/runs/r1/step-{i}", {"i": i})
    assert len(client.store) == 5
    await store.delete_prefix("ws/w1/runs/r1")
    assert client.store == {}


async def test_invalid_key_rejected() -> None:
    store, _ = _store()
    with pytest.raises(ValueError, match="invalid object key"):
        await store.put_json("ws/../secret", {})


async def test_delete_prefix_rejects_empty() -> None:
    store, _ = _store()
    with pytest.raises(ValueError, match="invalid object key prefix"):
        await store.delete_prefix("")
