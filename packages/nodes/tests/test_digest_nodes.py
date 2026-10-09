"""Digest: the two nodes. Add to Digest hands each item to `ctx.digests` and
reports where it landed; the Digest Trigger passes its injected item through."""

from typing import Any

import pytest
from tamtree_nodes import AddToDigestNode, DigestTriggerNode
from tamtree_nodes.testing import NodeTestContext
from tamtree_plugin_sdk import Item, NodeConfigurationError


class _RecordingDigests:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, Any, int]] = []

    async def add(self, digest: str, key: str, item: Any, *, index: int) -> dict[str, Any]:
        self.calls.append((digest, key, item, index))
        return {"digest": digest, "key": key, "position": index + 1, "releaseAt": "later"}


class _DigestContext(NodeTestContext):
    def __init__(self, *, digests: _RecordingDigests, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.digests = digests


def _items(*payloads: dict[str, Any]) -> list[Item]:
    return [Item.model_validate({"json": payload}) for payload in payloads]


async def test_add_to_digest_adds_each_item_under_its_key() -> None:
    digests = _RecordingDigests()
    ctx = _DigestContext(
        digests=digests,
        inputs={"main": _items({"share": "s1", "text": "a"}, {"share": "s2", "text": "b"})},
        params={
            "digest": "comments",
            "key": lambda item: item.json_["share"],
            "item": lambda item: {"text": item.json_["text"]},
        },
    )
    outputs = await AddToDigestNode().execute(ctx)
    assert digests.calls == [
        ("comments", "s1", {"text": "a"}, 0),
        ("comments", "s2", {"text": "b"}, 1),
    ]
    assert [item.json_["position"] for item in outputs["main"]] == [1, 2]
    assert outputs["main"][0].json_["digest"] == "comments"


async def test_an_empty_key_is_one_shared_group() -> None:
    digests = _RecordingDigests()
    ctx = _DigestContext(
        digests=digests,
        inputs={"main": _items({"n": 1})},
        params={"digest": "all", "key": None, "item": {"n": 1}},
    )
    await AddToDigestNode().execute(ctx)
    assert digests.calls[0][1] == ""


async def test_add_to_digest_outside_tamtree_fails_with_a_sentence() -> None:
    ctx = NodeTestContext(inputs={"main": _items({})}, params={"digest": "x"})
    with pytest.raises(NodeConfigurationError, match="inside Tamtree"):
        await AddToDigestNode().execute(ctx)


async def test_digest_trigger_passes_its_item_through() -> None:
    release = {"key": "s1", "items": [{"text": "a"}], "count": 1}
    ctx = NodeTestContext(inputs={"main": _items(release)})
    outputs = await DigestTriggerNode().execute(ctx)
    assert outputs["main"][0].json_ == release


async def test_digest_trigger_test_run_gets_one_empty_item() -> None:
    outputs = await DigestTriggerNode().execute(NodeTestContext())
    assert len(outputs["main"]) == 1


def test_manifests() -> None:
    trigger = DigestTriggerNode.manifest
    assert trigger.kind == "trigger"
    assert trigger.inputs == []
    params = {param.name: param for param in trigger.params}
    assert params["quiet_seconds"].default == 900
    assert params["max_wait_seconds"].default == 3600
    assert params["max_items"].default == 100
    assert params["max_items"].max_value == 1000
    assert all(param.literal_only for param in trigger.params)

    add = AddToDigestNode.manifest
    assert add.category == "Data"
    digest = next(param for param in add.params if param.name == "digest")
    assert digest.load_options_method == "digests"
    assert digest.required
