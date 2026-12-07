"""Knowledge indexing 3.1: a vector-store connection cannot point Tamtree at a
private address, unless the operator says that host is the store."""

from __future__ import annotations

import pytest
from tamtree_server.settings import Settings
from tamtree_server.store_egress import EgressPolicyError, guard_store_params, store_hosts


def _settings(**values: object) -> Settings:
    return Settings.model_validate({"TAMTREE_EGRESS_BLOCK_PRIVATE": True, **values})


def test_every_url_in_the_params_is_found_whatever_its_key() -> None:
    hosts = list(
        store_hosts(
            {
                "url": "http://qdrant:6333",
                "endpoint": "https://search.example.com",
                "hosts": ["https://a.example.com:9200", "not a url"],
                "shards": 2,
            }
        )
    )
    assert hosts == [
        ("qdrant", 6333),
        ("search.example.com", 443),
        ("a.example.com", 9200),
    ]


async def test_a_private_address_is_refused_where_private_ranges_are_blocked() -> None:
    with pytest.raises(EgressPolicyError, match="TAMTREE_VECTOR_STORE_PRIVATE_HOSTS"):
        await guard_store_params({"url": "http://127.0.0.1:6333"}, settings=_settings())


async def test_the_metadata_address_is_refused_too() -> None:
    with pytest.raises(EgressPolicyError):
        await guard_store_params({"url": "http://169.254.169.254/"}, settings=_settings())


async def test_the_operator_can_name_the_store_host() -> None:
    settings = _settings(TAMTREE_VECTOR_STORE_PRIVATE_HOSTS="localhost, qdrant")
    await guard_store_params({"url": "http://localhost:6333"}, settings=settings)
    await guard_store_params({"url": "http://qdrant:6333"}, settings=settings)


async def test_nothing_is_checked_where_private_ranges_are_allowed() -> None:
    dev = Settings.model_validate({"TAMTREE_EGRESS_BLOCK_PRIVATE": False})
    await guard_store_params({"url": "http://127.0.0.1:6333"}, settings=dev)


async def test_params_without_a_url_pass() -> None:
    await guard_store_params({"label": "in memory"}, settings=_settings())
