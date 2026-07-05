"""Safe wrapper objects (§6.7): every non-scalar value an expression can
reach is one of these views. Attribute access is resolved exclusively
against each wrapper's `_expr_attrs`, so the wrappers are the entire
attribute surface — there is no path from an expression to a raw Python
object's internals.

Missing dict keys resolve to `None` (not an error) to keep authoring
forgiving; everything else fails and surfaces as `ExpressionError`.
"""

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, ClassVar

from pydantic import BaseModel
from tamtree_sdk import Item

from tamtree_engine.expressions.errors import ExpressionError

__all__ = [
    "EnvAccessor",
    "ExecutionInfo",
    "ItemView",
    "NodeAccessor",
    "NodeProxy",
    "SafeDict",
    "SafeList",
    "WorkflowInfo",
    "unwrap",
    "wrap",
]


def wrap(value: Any) -> Any:
    """Wrap containers/models in safe views; scalars pass through as-is."""
    if isinstance(
        value,
        SafeDict | SafeList | ItemView | NodeProxy | WorkflowInfo | ExecutionInfo,
    ):
        return value
    if isinstance(value, BaseModel):
        return SafeDict(value.model_dump())
    if isinstance(value, Mapping):
        return SafeDict(value)
    if isinstance(value, list | tuple):
        return SafeList(value)
    return value


def unwrap(value: Any) -> Any:
    """Back to plain Python at the API boundary (whole-string expressions
    keep their native type, §6.7)."""
    if isinstance(value, SafeDict):
        return {key: unwrap(item) for key, item in value._data.items()}
    if isinstance(value, SafeList):
        return [unwrap(item) for item in value._data]
    if isinstance(value, ItemView):
        return {"json": unwrap(value.json), "binary": unwrap(value.binary)}
    if isinstance(value, NodeProxy):
        return {"json": unwrap(value.json), "items": unwrap(value.items)}
    if isinstance(value, WorkflowInfo):
        return {"id": value.id, "name": value.name}
    if isinstance(value, ExecutionInfo):
        return {"id": value.id}
    if isinstance(value, dict):
        return {key: unwrap(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [unwrap(item) for item in value]
    return value


class SafeDict:
    """Read-only dict view. Subscript with a missing key yields `None`;
    the expression surface exposes exactly the §6.7 dict methods."""

    _expr_attrs: ClassVar[frozenset[str]] = frozenset({"get", "keys", "values", "items"})

    def __init__(self, data: Mapping[str, Any]) -> None:
        self._data = dict(data)

    def __getitem__(self, key: Any) -> Any:
        return wrap(self._data.get(key))

    def get(self, key: Any, default: Any = None) -> Any:
        if key in self._data:
            return wrap(self._data[key])
        return default

    def keys(self) -> "SafeList":
        return SafeList(list(self._data.keys()))

    def values(self) -> "SafeList":
        return SafeList(list(self._data.values()))

    def items(self) -> "SafeList":
        return SafeList(list(self._data.items()))

    def __contains__(self, key: Any) -> bool:
        return key in self._data

    def __iter__(self) -> Iterator[Any]:
        return iter(self._data)

    def __len__(self) -> int:
        return len(self._data)

    def __bool__(self) -> bool:
        return bool(self._data)

    def __eq__(self, other: object) -> bool:
        return bool(self._data == unwrap(other))

    def __repr__(self) -> str:
        return repr(self._data)


class SafeList:
    """Read-only list view; elements are wrapped on access. The expression
    surface exposes exactly the §6.7 list methods."""

    _expr_attrs: ClassVar[frozenset[str]] = frozenset({"index", "count"})

    def __init__(self, data: Sequence[Any]) -> None:
        self._data = list(data)

    def __getitem__(self, key: Any) -> Any:
        if isinstance(key, slice):
            return SafeList(self._data[key])
        return wrap(self._data[key])

    def index(self, value: Any) -> int:
        return self._data.index(unwrap(value))

    def count(self, value: Any) -> int:
        return self._data.count(unwrap(value))

    def __contains__(self, value: Any) -> bool:
        return unwrap(value) in self._data

    def __iter__(self) -> Iterator[Any]:
        return (wrap(item) for item in self._data)

    def __len__(self) -> int:
        return len(self._data)

    def __bool__(self) -> bool:
        return bool(self._data)

    def __eq__(self, other: object) -> bool:
        return bool(self._data == unwrap(other))

    def __repr__(self) -> str:
        return repr(self._data)


class ItemView:
    """One output item as expressions see it (`$node(...).items` elements)."""

    _expr_attrs: ClassVar[frozenset[str]] = frozenset({"json", "binary"})

    def __init__(self, item: Item) -> None:
        self._item = item

    @property
    def json(self) -> SafeDict:
        return SafeDict(self._item.json_)

    @property
    def binary(self) -> SafeDict:
        refs = self._item.binary or {}
        return SafeDict({name: ref.model_dump() for name, ref in refs.items()})

    def __repr__(self) -> str:
        return f"Item({self._item.json_!r})"


class NodeProxy:
    """`$node("Name")` → `.json` (first output item's json, or `None` when
    the node emitted nothing) and `.items` (all output items)."""

    _expr_attrs: ClassVar[frozenset[str]] = frozenset({"json", "items"})

    def __init__(self, name: str, items: Sequence[Item]) -> None:
        self._name = name
        self._items = list(items)

    @property
    def json(self) -> SafeDict | None:
        return SafeDict(self._items[0].json_) if self._items else None

    @property
    def items(self) -> SafeList:
        return SafeList([ItemView(item) for item in self._items])

    def __repr__(self) -> str:
        return f"$node({self._name!r})"


@dataclass(frozen=True)
class WorkflowInfo:
    """`$workflow` — `.id`, `.name`."""

    id: str
    name: str

    _expr_attrs: ClassVar[frozenset[str]] = frozenset({"id", "name"})


@dataclass(frozen=True)
class ExecutionInfo:
    """`$execution` — `.id`."""

    id: str

    _expr_attrs: ClassVar[frozenset[str]] = frozenset({"id"})


class NodeAccessor:
    """`$node` — callable only: `$node("Name")` resolves upstream output."""

    _expr_attrs: ClassVar[frozenset[str]] = frozenset()

    def __init__(self, items_by_node: Mapping[str, Sequence[Item]]) -> None:
        self._items_by_node = dict(items_by_node)

    def __call__(self, name: Any) -> NodeProxy:
        if not isinstance(name, str):
            raise ExpressionError("$node() takes a node name string")
        if name not in self._items_by_node:
            raise ExpressionError(f"unknown node {name!r}")
        return NodeProxy(name, self._items_by_node[name])

    def __repr__(self) -> str:
        return "$node"


class EnvAccessor:
    """`$env("KEY")` — only keys allowlisted via `TAMTREE_EXPR_ENV_ALLOWLIST`
    are reachable (§6.7); an allowlisted-but-unset key resolves to `None`."""

    _expr_attrs: ClassVar[frozenset[str]] = frozenset()

    def __init__(self, env: Mapping[str, str], allowlist: frozenset[str]) -> None:
        self._env = dict(env)
        self._allowlist = allowlist

    def __call__(self, key: Any) -> str | None:
        if not isinstance(key, str):
            raise ExpressionError("$env() takes an environment variable name string")
        if key not in self._allowlist:
            raise ExpressionError(
                f"environment variable {key!r} is not in TAMTREE_EXPR_ENV_ALLOWLIST"
            )
        return self._env.get(key)

    def __repr__(self) -> str:
        return "$env"
