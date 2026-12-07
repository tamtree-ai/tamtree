"""2.16.0 `ClientCache` (knowledge indexing 3.5a): one client per
configuration, oldest out, and an evicted client closed only once nothing that
leased it is alive."""

from __future__ import annotations

import asyncio
import gc

import pytest
from tamtree_plugin_sdk import ClientCache


class _Client:
    def __init__(self, name: str) -> None:
        self.name = name
        self.closed = False

    async def close(self) -> None:
        self.closed = True


class _Holder:
    """Stands in for an adapter bound to a connection."""


def _cache(max_size: int = 2) -> ClientCache[_Client]:
    return ClientCache(close=lambda client: client.close(), max_size=max_size)


def test_one_configuration_is_one_client() -> None:
    cache = _cache()
    first = cache.lease(("http://a", "key"), lambda: _Client("a"), holder=_Holder())
    again = cache.lease(("http://a", "key"), lambda: _Client("other"), holder=_Holder())
    assert again is first
    assert len(cache) == 1


def test_the_key_holds_no_secret_in_plain_text() -> None:
    assert "hunter2" not in ClientCache.key_of(("http://a", "hunter2"))


async def test_the_oldest_goes_first_and_closes_once_nobody_holds_it() -> None:
    cache = _cache(max_size=2)
    holder_a = _Holder()
    a = cache.lease(("a",), lambda: _Client("a"), holder=holder_a)
    cache.lease(("b",), lambda: _Client("b"), holder=_Holder())
    # `a` is the least recently used; a third configuration pushes it out.
    cache.lease(("c",), lambda: _Client("c"), holder=_Holder())
    assert len(cache) == 2
    await asyncio.sleep(0)
    assert not a.closed, "still held by an adapter in the middle of a request"

    del holder_a
    gc.collect()
    await asyncio.sleep(0)
    assert a.closed


async def test_using_a_client_keeps_it_from_being_the_oldest() -> None:
    cache = _cache(max_size=2)
    a = cache.lease(("a",), lambda: _Client("a"), holder=_Holder())
    b = cache.lease(("b",), lambda: _Client("b"), holder=_Holder())
    cache.lease(("a",), lambda: _Client("a2"), holder=_Holder())  # a used again
    cache.lease(("c",), lambda: _Client("c"), holder=_Holder())
    gc.collect()
    await asyncio.sleep(0)
    assert b.closed and not a.closed


async def test_aclose_closes_everything() -> None:
    cache = _cache()
    client = cache.lease(("a",), lambda: _Client("a"), holder=_Holder())
    await cache.aclose()
    assert client.closed and len(cache) == 0


def test_a_cache_needs_room_for_one() -> None:
    with pytest.raises(ValueError):
        _cache(max_size=0)


def test_a_holder_collected_while_a_client_is_built_does_not_deadlock() -> None:
    """Building a client allocates, and an allocation can run the garbage
    collector. Collecting an old holder releases its lease from inside
    `lease`, on the same thread; that must not wait on the lock `lease`
    already holds."""
    import threading

    cache = _cache(max_size=1)
    old = _Holder()
    old.cycle = old  # type: ignore[attr-defined]  # freed only by the collector
    cache.lease(("http://a", ""), lambda: _Client("a"), holder=old)
    del old

    def build() -> _Client:
        gc.collect()  # the collector runs mid-build, as an allocation can make it
        return _Client("b")

    done = threading.Event()

    def lease_again() -> None:
        cache.lease(("http://b", ""), build, holder=_Holder())
        done.set()

    worker = threading.Thread(target=lease_again, daemon=True)
    worker.start()
    worker.join(timeout=5)
    assert done.is_set(), "lease deadlocked releasing a holder collected mid-build"
