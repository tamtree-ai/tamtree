"""§6.10 event fan-out over Redis.

Lifecycle/step events ride the Redis Stream `run:{run_id}:events`
(`XADD MAXLEN ~ 4096`; the key expires 24 h after the terminal event). The
stream entry ID is the SSE `id:` field, so `Last-Event-ID` reconnects replay
from exactly that position natively. Token deltas ride the best-effort
pub/sub channel `run:{run_id}:tokens` and are explicitly excluded from
replay guarantees (TD3).

Implements the engine's `EventPublisher` protocol (worker side) plus the
`subscribe` reader the SSE endpoint uses (API side).
"""

import asyncio
import contextlib
from collections.abc import AsyncIterator
from typing import Any

from redis.asyncio import Redis
from tamtree_sdk.events import RunEvent, TokenEvent, run_event_adapter

__all__ = ["RedisRunEventStream"]

TERMINAL_EVENTS = frozenset({"run_complete", "run_failed"})
POST_TERMINAL_TTL_SECONDS = 86_400  # 24 h (§6.10)
STREAM_MAXLEN = 4096


def _events_key(run_id: str) -> str:
    return f"run:{run_id}:events"


def _seq_key(run_id: str) -> str:
    return f"run:{run_id}:seq"


def _tokens_channel(run_id: str) -> str:
    return f"run:{run_id}:tokens"


def _text(value: Any) -> str:
    return value.decode() if isinstance(value, bytes) else str(value)


class RedisRunEventStream:
    """Publisher (worker) + reader (API) over one Redis client."""

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def publish(self, event: RunEvent) -> str:
        """Stamp the per-run monotonic `seq`, append to the stream, return
        the entry ID (the SSE `id:`)."""
        seq = int(await self._redis.incr(_seq_key(event.run_id)))
        stamped = event.model_copy(update={"seq": seq})
        entry_id = await self._redis.xadd(
            _events_key(event.run_id),
            {"data": stamped.model_dump_json()},
            maxlen=STREAM_MAXLEN,
            approximate=True,
        )
        return _text(entry_id)

    async def publish_token(self, event: TokenEvent) -> None:
        """Best-effort token delta — no replay, no delivery guarantee."""
        await self._redis.publish(_tokens_channel(event.run_id), event.model_dump_json())

    async def close_run(self, run_id: str) -> None:
        """Start the 24 h post-terminal TTL; idempotent."""
        await self._redis.expire(_events_key(run_id), POST_TERMINAL_TTL_SECONDS)
        await self._redis.expire(_seq_key(run_id), POST_TERMINAL_TTL_SECONDS)

    async def subscribe(
        self,
        run_id: str,
        last_event_id: str | None = None,
        *,
        block_ms: int = 1_000,
    ) -> AsyncIterator[tuple[str, RunEvent]]:
        """Replay every event after `last_event_id` (exclusive; None = from
        the start), then live-tail. Yields (stream entry ID, event) and ends
        after a terminal event."""
        position = last_event_id or "0-0"
        while True:
            batches: Any = await self._redis.xread(
                {_events_key(run_id): position}, count=256, block=block_ms
            )
            for _key, entries in batches or []:
                for raw_id, fields in entries:
                    entry_id = _text(raw_id)
                    data = fields.get(b"data", fields.get("data"))
                    event = run_event_adapter.validate_json(_text(data))
                    yield entry_id, event
                    position = entry_id
                    if event.event in TERMINAL_EVENTS:
                        return

    async def subscribe_with_tokens(
        self,
        run_id: str,
        last_event_id: str | None = None,
        *,
        block_ms: int = 1_000,
    ) -> AsyncIterator[tuple[str, RunEvent]]:
        """Lifecycle replay/tail merged with live token deltas (best-effort).

        Token events use synthetic SSE ids (`token-…`) and are never part of
        the replayable stream (§6.10).
        """
        queue: asyncio.Queue[tuple[str, RunEvent] | None] = asyncio.Queue()
        done = asyncio.Event()

        async def lifecycle() -> None:
            try:
                async for entry_id, event in self.subscribe(
                    run_id, last_event_id, block_ms=block_ms
                ):
                    await queue.put((entry_id, event))
                    if event.event in TERMINAL_EVENTS:
                        done.set()
                        return
            finally:
                done.set()
                await queue.put(None)

        async def tokens() -> None:
            pubsub = self._redis.pubsub()
            await pubsub.subscribe(_tokens_channel(run_id))
            try:
                while not done.is_set():
                    message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=0.2)
                    if not message or message.get("type") != "message":
                        continue
                    data = message.get("data")
                    if data is None:
                        continue
                    event = run_event_adapter.validate_json(_text(data))
                    if event.event != "token":
                        continue
                    token_id = f"token-{event.ts.timestamp():.6f}"
                    await queue.put((token_id, event))
            finally:
                await pubsub.aclose()  # type: ignore[no-untyped-call]

        lifecycle_task = asyncio.create_task(lifecycle())
        tokens_task = asyncio.create_task(tokens())
        try:
            while True:
                item = await queue.get()
                if item is None:
                    break
                yield item
                if item[1].event in TERMINAL_EVENTS:
                    break
        finally:
            done.set()
            lifecycle_task.cancel()
            tokens_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await lifecycle_task
                await tokens_task
