"""A bounded cache of vendor clients, one per connection (2.16.0).

A vector-store adapter is bound per connection (`for_connection`), and core
binds one for every search and every ingest. Building a vendor client each time
opens a connection pool each time and leaks it: Qdrant's adapter did exactly
that, and OpenSearch's cache evicted the *newest* entry and closed it under a
request still using it (knowledge indexing 3.5a).

`ClientCache` keeps one client per configuration, least recently used out, and
closes an evicted client only once no adapter that leased it is still alive.
The key is hashed, so a credential in it is never held as plain text.

    _CLIENTS: ClientCache[AsyncQdrantClient] = ClientCache(close=lambda c: c.close())

    def _client(self) -> AsyncQdrantClient:
        return _CLIENTS.lease((self._url, self._api_key or ""), self._build, holder=self)
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import threading
import weakref
from collections import OrderedDict
from collections.abc import Awaitable, Callable, Sequence

__all__ = ["ClientCache"]

logger = logging.getLogger(__name__)


class _Entry[T]:
    __slots__ = ("client", "evicted", "live")

    def __init__(self, client: T) -> None:
        self.client = client
        self.live = 0
        self.evicted = False


class ClientCache[T]:
    """One client per configuration, at most `max_size` of them."""

    def __init__(self, *, close: Callable[[T], Awaitable[object]], max_size: int = 32) -> None:
        if max_size < 1:
            raise ValueError("max_size must be at least 1")
        self._close = close
        self._max_size = max_size
        self._entries: OrderedDict[str, _Entry[T]] = OrderedDict()
        # Re-entrant: `factory()` and `weakref.finalize` allocate, an allocation
        # can run the garbage collector, and collecting an old holder runs
        # `_release` on this same thread while `lease` still holds the lock.
        # A plain Lock deadlocks there (it did, under the conformance suite).
        self._lock = threading.RLock()
        # Close tasks in flight, held so the loop cannot drop one unfinished.
        self._closing: set[asyncio.Task[None]] = set()

    @staticmethod
    def key_of(parts: Sequence[str]) -> str:
        """The cache key for a configuration: a hash, so a secret in it is not
        kept as plain text in a long-lived dict."""
        return hashlib.sha256("\x00".join(parts).encode()).hexdigest()

    def lease(self, parts: Sequence[str], factory: Callable[[], T], *, holder: object) -> T:
        """The client for this configuration, built by `factory` on first use.
        `holder` is the adapter using it: an evicted client is closed only once
        every holder that leased it has been collected."""
        key = self.key_of(parts)
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                entry = _Entry(factory())
                self._entries[key] = entry
            else:
                self._entries.move_to_end(key)
            entry.live += 1
            weakref.finalize(holder, self._release, entry)
            while len(self._entries) > self._max_size:
                _, oldest = self._entries.popitem(last=False)
                oldest.evicted = True
                if oldest.live == 0:
                    self._close_soon(oldest.client)
            return entry.client

    def __len__(self) -> int:
        return len(self._entries)

    def clear(self) -> None:
        """Forget every client without closing it (tests reset module state)."""
        with self._lock:
            self._entries.clear()

    async def aclose(self) -> None:
        """Close every cached client (shutdown)."""
        with self._lock:
            entries = list(self._entries.values())
            self._entries.clear()
        for entry in entries:
            await self._close_quietly(entry.client)

    def _release(self, entry: _Entry[T]) -> None:
        with self._lock:
            entry.live -= 1
            done = entry.evicted and entry.live == 0
        if done:
            self._close_soon(entry.client)

    def _close_soon(self, client: T) -> None:
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            return  # no loop to close it on; it goes with the process
        task = loop.create_task(self._close_quietly(client))
        self._closing.add(task)
        task.add_done_callback(self._closing.discard)

    async def _close_quietly(self, client: T) -> None:
        try:
            await self._close(client)
        except Exception:  # a client that will not close is not worth a failure
            logger.debug("closing a cached client failed", exc_info=True)
