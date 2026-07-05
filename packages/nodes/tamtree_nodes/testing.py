"""Test helper for node authors (seed of the P5.4 NodeTestKit):
`FakeExecutionContext` plus per-item params — a param value may be a
callable(item) so routing tests can vary per item without the engine's
expression evaluator — and an injectable httpx.MockTransport."""

from typing import Any

import httpx
from tamtree_sdk import Item
from tamtree_sdk.testing import FakeExecutionContext


class NodeTestContext(FakeExecutionContext):
    def __init__(self, *, transport: httpx.MockTransport | None = None, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._transport = transport

    def param(self, name: str, item: Item | None = None) -> Any:
        value = self._params.get(name)
        return value(item) if callable(value) else value

    def http(self) -> httpx.AsyncClient:
        if self._transport is None:
            raise AssertionError("test did not provide a MockTransport")
        return httpx.AsyncClient(transport=self._transport)
