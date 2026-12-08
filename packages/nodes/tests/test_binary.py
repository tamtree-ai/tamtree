import pytest
from tamtree_nodes.binary import require_binary
from tamtree_plugin_sdk import BinaryRef, Item, StepExecutionError


def _ref(name: str) -> BinaryRef:
    return BinaryRef(
        id=name,
        file_name=f"{name}.bin",
        mime_type="application/octet-stream",
        size_bytes=1,
        storage_key=f"ws/w1/binary/{name}",
    )


def test_returns_the_named_attachment() -> None:
    ref = _ref("audio")
    item = Item.model_validate({"json": {}, "binary": {"audio": ref}})
    assert require_binary(item, "audio") == ref


def test_missing_after_a_dry_run_names_the_dry_run() -> None:
    item = Item.model_validate({"json": {"status": "dry_run", "body": None}})
    with pytest.raises(StepExecutionError, match="ran as a dry run") as raised:
        require_binary(item, "audio")
    assert raised.value.retryable is False


def test_missing_lists_the_attachments_the_item_does_have() -> None:
    item = Item.model_validate({"json": {}, "binary": {"data": _ref("data")}})
    with pytest.raises(StepExecutionError, match=r"No 'audio' file.*It has 'data'"):
        require_binary(item, "audio")


def test_missing_on_an_item_with_no_files() -> None:
    with pytest.raises(StepExecutionError, match="It has no files") as raised:
        require_binary(Item(), "audio")
    assert raised.value.retryable is False
