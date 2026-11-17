"""The §6.7 wrapper objects in isolation: the conversions back to plain Python,
the container protocol each view implements, and the argument errors of the
`$node` / `$env` accessors. `test_expressions.py` drives them through the
evaluator; this file pins the pieces it never reaches."""

import pytest
from tamtree_engine.expressions import ExpressionError
from tamtree_engine.expressions.wrappers import (
    EnvAccessor,
    ExecutionInfo,
    ItemView,
    NodeAccessor,
    NodeProxy,
    SafeDict,
    SafeList,
    WorkflowInfo,
    unwrap,
)
from tamtree_plugin_sdk import BinaryRef, Item

DOC = BinaryRef(id="b1", mime_type="text/plain", size_bytes=1, storage_key="ws/w/binary/b1")


class TestUnwrap:
    def test_item_view(self) -> None:
        view = ItemView(Item(json={"a": 1}, binary={"doc": DOC}))
        plain = unwrap(view)
        assert plain["json"] == {"a": 1}
        assert plain["binary"]["doc"]["storage_key"] == "ws/w/binary/b1"

    def test_node_proxy(self) -> None:
        proxy = NodeProxy("Set", [Item(json={"a": 1})])
        assert unwrap(proxy) == {"json": {"a": 1}, "items": [{"json": {"a": 1}, "binary": {}}]}

    def test_info_objects(self) -> None:
        assert unwrap(WorkflowInfo(id="w1", name="Greet")) == {"id": "w1", "name": "Greet"}
        assert unwrap(ExecutionInfo(id="e1")) == {"id": "e1"}

    def test_plain_containers_are_walked(self) -> None:
        nested = {"list": (SafeDict({"a": 1}),), "dict": {"inner": SafeList([1])}}
        assert unwrap(nested) == {"list": [{"a": 1}], "dict": {"inner": [1]}}


class TestSafeDict:
    def test_container_protocol(self) -> None:
        data = SafeDict({"a": 1, "b": 2})
        assert "a" in data
        assert list(data) == ["a", "b"]
        assert len(data) == 2
        assert data
        assert not SafeDict({})
        assert data == {"a": 1, "b": 2}
        assert data == SafeDict({"a": 1, "b": 2})
        assert repr(data) == "{'a': 1, 'b': 2}"

    def test_get_returns_default_for_missing_key(self) -> None:
        assert SafeDict({}).get("x", "fallback") == "fallback"


class TestSafeList:
    def test_container_protocol(self) -> None:
        data = SafeList([{"a": 1}, 2])
        assert data.index(2) == 1
        assert data.count(2) == 1
        assert {"a": 1} in data
        assert isinstance(next(iter(data)), SafeDict)
        assert len(data) == 2
        assert data
        assert not SafeList([])
        assert data == [{"a": 1}, 2]
        assert repr(data) == "[{'a': 1}, 2]"

    def test_slice_stays_wrapped(self) -> None:
        assert isinstance(SafeList([1, 2, 3])[1:], SafeList)


class TestReprs:
    def test_item_view(self) -> None:
        assert repr(ItemView(Item(json={"a": 1}))) == "Item({'a': 1})"

    def test_node_proxy_names_its_port(self) -> None:
        assert repr(NodeProxy("Set", [])) == "$node('Set')"
        assert repr(NodeProxy("If", [], "true")) == "$node('If', 'true')"

    def test_accessors(self) -> None:
        assert repr(NodeAccessor({})) == "$node"
        assert repr(EnvAccessor({}, frozenset())) == "$env"

    def test_empty_port_has_no_json(self) -> None:
        assert NodeProxy("Set", []).json is None


class TestAccessorErrors:
    def test_node_name_must_be_a_string(self) -> None:
        with pytest.raises(ExpressionError, match="node name string"):
            NodeAccessor({"Set": {"main": []}})(1)

    def test_node_port_must_be_a_string(self) -> None:
        with pytest.raises(ExpressionError, match="port name string"):
            NodeAccessor({"Set": {"main": []}})("Set", 1)

    def test_node_without_main_names_a_branch(self) -> None:
        with pytest.raises(ExpressionError, match=r"name a branch: \$node\('If', 'false'\)"):
            NodeAccessor({"If": {"true": [], "false": []}})("If")

    def test_env_key_must_be_a_string(self) -> None:
        with pytest.raises(ExpressionError, match="variable name string"):
            EnvAccessor({}, frozenset())(1)
