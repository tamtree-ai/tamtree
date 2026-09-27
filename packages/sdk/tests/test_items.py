import pytest
from pydantic import ValidationError
from tamtree_plugin_sdk import BinaryRef, Item


def test_item_defaults_to_empty_json() -> None:
    item = Item()
    assert item.json_ == {}
    assert item.binary is None


def test_item_accepts_json_alias() -> None:
    item = Item.model_validate({"json": {"a": 1}})
    assert item.json_ == {"a": 1}


def test_item_serializes_with_json_alias() -> None:
    item = Item.model_validate({"json": {"a": 1}})
    assert item.model_dump(by_alias=True) == {"json": {"a": 1}, "binary": None}


def test_item_roundtrip_with_binary() -> None:
    ref = BinaryRef(id="b1", mime_type="image/png", size_bytes=3, storage_key="ws/w1/binary/b1")
    item = Item.model_validate({"json": {}, "binary": {"photo": ref.model_dump()}})
    restored = Item.model_validate(item.model_dump(by_alias=True))
    assert restored == item
    assert restored.binary is not None
    assert restored.binary["photo"].storage_key == "ws/w1/binary/b1"


def test_binary_ref_requires_mime_and_size() -> None:
    with pytest.raises(ValidationError):
        BinaryRef.model_validate({"id": "b1", "storage_key": "ws/w1/binary/b1"})
