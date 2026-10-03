"""Safe wrapper objects (§6.7): every non-scalar value an expression can
reach is one of these views. Attribute access is resolved exclusively
against each wrapper's `_expr_attrs`, so the wrappers are the entire
attribute surface — there is no path from an expression to a raw Python
object's internals.

Missing dict keys resolve to `None` (not an error) to keep authoring
forgiving; everything else fails and surfaces as `ExpressionError`.
"""

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, ClassVar

from pydantic import BaseModel
from tamtree_plugin_sdk import Item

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
    """`$node("Name")` / `$node("Name", "port")` → `.json` (first output item's
    json, or `None` when that port emitted nothing) and `.items` (all of them).

    The port is carried only so `repr` can say which one this is; everything
    below it is the same list it always was.
    """

    _expr_attrs: ClassVar[frozenset[str]] = frozenset({"json", "items"})

    def __init__(self, name: str, items: Sequence[Item], port: str = "main") -> None:
        self._name = name
        self._items = list(items)
        self._port = port

    @property
    def json(self) -> SafeDict | None:
        return SafeDict(self._items[0].json_) if self._items else None

    @property
    def items(self) -> SafeList:
        return SafeList([ItemView(item) for item in self._items])

    def __repr__(self) -> str:
        if self._port == "main":
            return f"$node({self._name!r})"
        return f"$node({self._name!r}, {self._port!r})"


@dataclass(frozen=True)
class WorkflowInfo:
    """`$workflow` — `.id`, `.name`."""

    id: str
    name: str

    _expr_attrs: ClassVar[frozenset[str]] = frozenset({"id", "name"})


@dataclass(frozen=True)
class ExecutionInfo:
    """`$execution` — `.id`, and (§17.13) the resume URL of a webhook-mode Wait
    node reachable after this step: `.resume_url` when exactly one is, or
    `.resume_url_for("wait-id")` to name one.

    The URLs are minted *before* the step runs (`resume_urls`, node id → URL),
    because minting is I/O and evaluation is not; only a step whose params
    mention `$execution.resume_url…` gets any. The Wait finds the same token
    when it is reached, so the URL a step sends is the one the Wait waits on
    (n8n `$execution.resumeUrl` parity)."""

    id: str
    resume_urls: Mapping[str, str] = field(default_factory=dict)

    _expr_attrs: ClassVar[frozenset[str]] = frozenset({"id", "resume_url", "resume_url_for"})

    @property
    def resume_url(self) -> str:
        if len(self.resume_urls) == 1:
            return next(iter(self.resume_urls.values()))
        if not self.resume_urls:
            raise ExpressionError(
                "$execution.resume_url needs a Wait node set to 'Until a webhook is called'"
                " after this step, and there is none"
            )
        names = ", ".join(f'"{node_id}"' for node_id in sorted(self.resume_urls))
        raise ExpressionError(
            f"$execution.resume_url is ambiguous: more than one webhook Wait follows this step"
            f' ({names}). Name one with $execution.resume_url_for("<wait node>").'
        )

    def resume_url_for(self, node_id: str) -> str:
        url = self.resume_urls.get(str(node_id))
        if url is None:
            known = ", ".join(f'"{name}"' for name in sorted(self.resume_urls)) or "none"
            raise ExpressionError(
                f"no webhook Wait named {node_id!r} follows this step (reachable: {known})"
            )
        return url


class NodeAccessor:
    """`$node` — callable only: `$node("Name")` resolves an upstream node's
    `main` output, and `$node("Name", "port")` one of its other outputs.

    **Ports, not If.** The second argument is not a branch feature; it is the
    address of one of the outputs the node's *manifest* declares. An If happens
    to declare `true`/`false`, a Switch declares `"0".."N"`, and everything else
    declares `main` — one rule, and the kernel still imports no concrete node
    package (§20.2 rule 4).

    **Three errors, and the reason each is an error.** An unknown node and an
    undeclared port are typos, and both name what *is* available. A node with no
    `main` output, addressed without a port, is the interesting one: before
    this, `$node("if_1")` quietly resolved to nothing, which is the failure mode
    D-V7 exists to prevent — a run that works today and silently reads empty at
    3am. It now says which branches the step actually has.

    The one thing that is **not** an error is a *declared* port that received
    nothing: that resolves to `[]`, because a node routing items drops its empty
    ports from the output doc, so for a declared port "absent" means "zero".
    Telling the two apart is why the scope is seeded from the manifest rather
    than built from the stored doc alone.
    """

    _expr_attrs: ClassVar[frozenset[str]] = frozenset()

    def __init__(self, items_by_node: Mapping[str, Mapping[str, Sequence[Item]]]) -> None:
        self._items_by_node = {node: dict(ports) for node, ports in items_by_node.items()}

    def __call__(self, name: Any, port: Any = None) -> NodeProxy:
        if not isinstance(name, str):
            raise ExpressionError("$node() takes a node name string")
        if name not in self._items_by_node:
            raise ExpressionError(f"unknown node {name!r}")
        ports = self._items_by_node[name]
        if port is None:
            if "main" not in ports:
                declared = sorted(ports)
                hint = f" — name a branch: $node({name!r}, {declared[0]!r})" if declared else ""
                raise ExpressionError(f"node {name!r} has no 'main' output{hint}")
            port = "main"
        elif not isinstance(port, str):
            raise ExpressionError("$node() takes a port name string")
        elif port not in ports:
            known = ", ".join(sorted(ports)) or "none"
            raise ExpressionError(f"node {name!r} has no {port!r} output (outputs: {known})")
        return NodeProxy(name, ports[port], port)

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
