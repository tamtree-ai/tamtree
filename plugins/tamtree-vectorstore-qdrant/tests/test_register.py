"""`register()` adds one unbound, connection-configurable adapter (A6).

There is no instance-wide Qdrant any more (ADR D1): every knowledge base names a
connection, and `for_connection` binds its URL and API key.
"""

from typing import Any

from tamtree_plugin_sdk import GROUP_VECTOR_STORES
from tamtree_plugin_sdk.testing import RecordingRegistrar
from tamtree_plugin_sdk.vectorstore import ConnectionConfigurable, VectorStoreAdapter
from tamtree_vectorstore_qdrant import QdrantAdapter, register


def test_registers_an_unbound_adapter_with_or_without_a_host() -> None:
    hosts: list[Any] = [None, object()]
    for host in hosts:
        registry = RecordingRegistrar(host=host)
        register(registry)
        assert registry.names(GROUP_VECTOR_STORES) == ["qdrant"]


def test_the_adapter_is_configured_per_connection() -> None:
    adapter = QdrantAdapter("", None)
    assert isinstance(adapter, ConnectionConfigurable)
    bound = adapter.for_connection(
        params={"url": "http://qdrant:6333"}, credential={"api_key": "k"}
    )
    assert isinstance(bound, VectorStoreAdapter)
    assert bound is not adapter
    assert (bound._url, bound._api_key) == ("http://qdrant:6333", "k")


def test_no_api_key_is_a_valid_local_connection() -> None:
    bound = QdrantAdapter("", None).for_connection(params={"url": "http://q:6333"}, credential={})
    assert bound._api_key is None
