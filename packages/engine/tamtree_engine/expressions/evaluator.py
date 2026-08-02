"""§6.7 evaluator: `$var` mangling, `ast.parse(mode="eval")`, an allowlist
walker that rejects unknown node types (never a blocklist), and a tree
interpreter over the safe wrappers.

Evaluation never touches `eval`/`exec` or raw builtins: names resolve only
to `$`-variables and the whitelisted functions, attributes only through
wrapper `_expr_attrs` or the whitelisted str/dict/list methods.
"""

import ast
import operator
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from tamtree_sdk import Item

from tamtree_engine.expressions.errors import ExpressionError
from tamtree_engine.expressions.wrappers import (
    EnvAccessor,
    ExecutionInfo,
    NodeAccessor,
    SafeDict,
    SafeList,
    WorkflowInfo,
    unwrap,
    wrap,
)

__all__ = ["ExpressionScope", "evaluate"]

_DOLLAR_PREFIX = "_TT_DOLLAR_"
_DOLLAR_NAMES = frozenset(
    {
        "json",
        "binary",
        "item",
        "node",
        "now",
        "today",
        "env",
        "workflow",
        "execution",
        "params",
        "vars",
    }
)
_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")

# §6.7 whitelists — exactly these, nothing more.
_FUNCTIONS: dict[str, Callable[..., Any]] = {
    "len": len,
    "min": min,
    "max": max,
    "sum": sum,
    "abs": abs,
    "round": round,
    "sorted": sorted,
    "str": str,
    "int": int,
    "float": float,
    "bool": bool,
    "list": list,
    "dict": dict,
}
_STR_METHODS = frozenset(
    {"upper", "lower", "strip", "split", "join", "replace", "startswith", "endswith", "title"}
)
_DICT_METHODS = frozenset({"get", "keys", "values", "items"})
_LIST_METHODS = frozenset({"index", "count"})

_ALLOWED_NODES: frozenset[type[ast.AST]] = frozenset(
    {
        ast.Expression,
        ast.Constant,
        ast.Name,
        ast.Load,
        ast.Attribute,
        ast.Subscript,
        ast.Slice,
        ast.UnaryOp,
        ast.UAdd,
        ast.USub,
        ast.Not,
        ast.BinOp,
        ast.Add,
        ast.Sub,
        ast.Mult,
        ast.Div,
        ast.FloorDiv,
        ast.Mod,
        ast.Pow,
        ast.Compare,
        ast.Eq,
        ast.NotEq,
        ast.Lt,
        ast.LtE,
        ast.Gt,
        ast.GtE,
        ast.In,
        ast.NotIn,
        ast.Is,
        ast.IsNot,
        ast.BoolOp,
        ast.And,
        ast.Or,
        ast.IfExp,
        ast.Call,
        ast.keyword,
    }
)

_FORBIDDEN_LABELS: dict[type[ast.AST], str] = {
    ast.Lambda: "lambda",
    ast.ListComp: "comprehension",
    ast.SetComp: "comprehension",
    ast.DictComp: "comprehension",
    ast.GeneratorExp: "comprehension",
    ast.NamedExpr: "assignment expression",
    ast.JoinedStr: "f-string",
    ast.FormattedValue: "f-string",
    ast.List: "list literal",
    ast.Tuple: "tuple literal",
    ast.Dict: "dict literal",
    ast.Set: "set literal",
    ast.Starred: "argument unpacking",
    ast.Await: "await",
}

_BIN_OPS: dict[type[ast.operator], Callable[[Any, Any], Any]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPS: dict[type[ast.unaryop], Callable[[Any], Any]] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
    ast.Not: operator.not_,
}
_CMP_OPS: dict[type[ast.cmpop], Callable[[Any, Any], Any]] = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
    ast.In: lambda a, b: a in b,
    ast.NotIn: lambda a, b: a not in b,
    ast.Is: operator.is_,
    ast.IsNot: operator.is_not,
}


@dataclass(frozen=True)
class ExpressionScope:
    """Everything the §6.7 variables resolve against. Assembled by the node
    executor per item (P1.5+); tests construct it directly. `env` is the raw
    environment mapping — `env_allowlist` (from `TAMTREE_EXPR_ENV_ALLOWLIST`)
    gates which keys `$env()` may reach."""

    item: Item = field(default_factory=Item)
    item_index: int = 0
    node_items: Mapping[str, Sequence[Item]] = field(default_factory=dict)
    workflow_id: str = ""
    workflow_name: str = ""
    execution_id: str = ""
    params: Mapping[str, Any] = field(default_factory=dict)
    # §6.7 `$vars`: the run's variable snapshot, fixed when the activity was
    # dispatched. Read-only here by construction — the evaluator's allowlist
    # has no assignment form, and writes go through `ctx.set_variable`.
    variables: Mapping[str, Any] = field(default_factory=dict)
    env: Mapping[str, str] = field(default_factory=dict)
    env_allowlist: frozenset[str] = frozenset()
    now: datetime | None = None  # fixed clock for tests; None -> UTC wall clock


def _scan_string_end(text: str, start: int) -> int:
    """Index just past the string literal opening at `text[start]`."""
    quote = text[start]
    i = start + 1
    while i < len(text):
        if text[i] == "\\":
            i += 2
        elif text[i] == quote:
            return i + 1
        else:
            i += 1
    return len(text)  # unterminated; ast.parse reports the syntax error


def _mangle_dollars(source: str, expression: str) -> str:
    """Rewrite `$name` (outside string literals) to a parseable identifier."""
    if _DOLLAR_PREFIX in source:
        raise ExpressionError(f"{_DOLLAR_PREFIX!r} is reserved", expression)
    out: list[str] = []
    i = 0
    while i < len(source):
        ch = source[i]
        if ch in {"'", '"'}:
            end = _scan_string_end(source, i)
            out.append(source[i:end])
            i = end
        elif ch == "$":
            match = _IDENT_RE.match(source, i + 1)
            if match is None:
                raise ExpressionError("stray '$' — expected a variable like $json", expression)
            name = match.group(0)
            if name not in _DOLLAR_NAMES:
                raise ExpressionError(f"unknown variable ${name}", expression)
            out.append(_DOLLAR_PREFIX + name)
            i = match.end()
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _validate(tree: ast.AST, expression: str) -> None:
    """Reject by allowlist (§6.7): unknown node types, non-scalar constants,
    dunder/private attributes, `**` unpacking."""
    for node in ast.walk(tree):
        if type(node) not in _ALLOWED_NODES:
            label = _FORBIDDEN_LABELS.get(type(node), type(node).__name__)
            raise ExpressionError(f"{label} is not allowed in expressions", expression)
        if (
            isinstance(node, ast.Constant)
            and node.value is not None
            and not isinstance(node.value, str | int | float | bool)
        ):
            raise ExpressionError(
                f"{type(node.value).__name__} constant is not allowed in expressions", expression
            )
        if isinstance(node, ast.Attribute) and node.attr.startswith("_"):
            raise ExpressionError("dunder/private attribute access is forbidden", expression)
        if isinstance(node, ast.keyword) and node.arg is None:
            raise ExpressionError("argument unpacking is not allowed in expressions", expression)


def _type_name(value: Any) -> str:
    if isinstance(value, SafeDict):
        return "dict"
    if isinstance(value, SafeList):
        return "list"
    return type(value).__name__


class _Evaluator:
    def __init__(self, dollars: Mapping[str, Any]) -> None:
        self._dollars = dollars

    def eval(self, node: ast.expr) -> Any:
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, ast.Name):
            return self._name(node)
        if isinstance(node, ast.Attribute):
            return self._attribute(node)
        if isinstance(node, ast.Subscript):
            return self._subscript(node)
        if isinstance(node, ast.UnaryOp):
            return self._apply(_UNARY_OPS[type(node.op)], self.eval(node.operand))
        if isinstance(node, ast.BinOp):
            return self._apply(_BIN_OPS[type(node.op)], self.eval(node.left), self.eval(node.right))
        if isinstance(node, ast.Compare):
            return self._compare(node)
        if isinstance(node, ast.BoolOp):
            return self._bool_op(node)
        if isinstance(node, ast.IfExp):
            return self.eval(node.body) if self.eval(node.test) else self.eval(node.orelse)
        if isinstance(node, ast.Call):
            return self._call(node)
        raise ExpressionError(f"{type(node).__name__} is not allowed in expressions")

    def _name(self, node: ast.Name) -> Any:
        if node.id.startswith(_DOLLAR_PREFIX):
            name = node.id.removeprefix(_DOLLAR_PREFIX)
            if name in self._dollars:
                return self._dollars[name]
        if node.id in _FUNCTIONS:
            return _FUNCTIONS[node.id]
        shown = node.id.replace(_DOLLAR_PREFIX, "$")
        raise ExpressionError(
            f"name {shown!r} is not defined; only $-variables and "
            "whitelisted functions are available"
        )

    def _attribute(self, node: ast.Attribute) -> Any:
        base = self.eval(node.value)
        attr = node.attr
        expr_attrs = getattr(type(base), "_expr_attrs", None)
        if expr_attrs is not None:  # wrapper objects: their declared surface only
            if attr in expr_attrs:
                return getattr(base, attr)
            raise ExpressionError(f"attribute {attr!r} is not available on {_type_name(base)}")
        if isinstance(base, str) and attr in _STR_METHODS:
            return getattr(base, attr)
        # plain dict/list values arise from whitelisted dict()/list()/sorted()
        # calls; their §6.7 methods stay available.
        if isinstance(base, dict) and attr in _DICT_METHODS:
            return getattr(base, attr)
        if isinstance(base, list) and attr in _LIST_METHODS:
            return getattr(base, attr)
        raise ExpressionError(f"attribute {attr!r} is not available on {_type_name(base)}")

    def _subscript(self, node: ast.Subscript) -> Any:
        base = self.eval(node.value)
        if isinstance(node.slice, ast.Slice):
            key: Any = slice(
                self.eval(node.slice.lower) if node.slice.lower else None,
                self.eval(node.slice.upper) if node.slice.upper else None,
                self.eval(node.slice.step) if node.slice.step else None,
            )
        else:
            key = self.eval(node.slice)
        try:
            return base[key]
        except KeyError:
            return None  # missing keys resolve to None (§6.7)
        except ExpressionError:
            raise
        except Exception as error:
            raise ExpressionError(str(error)) from error

    def _compare(self, node: ast.Compare) -> bool:
        left = self.eval(node.left)
        for op, comparator in zip(node.ops, node.comparators, strict=True):
            right = self.eval(comparator)
            if not self._apply(_CMP_OPS[type(op)], left, right):
                return False
            left = right
        return True

    def _bool_op(self, node: ast.BoolOp) -> Any:
        is_and = isinstance(node.op, ast.And)
        result: Any = None
        for value_node in node.values:  # short-circuit like Python's and/or
            result = self.eval(value_node)
            if is_and and not result:
                return result
            if not is_and and result:
                return result
        return result

    def _call(self, node: ast.Call) -> Any:
        func = self.eval(node.func)
        args = [self.eval(arg) for arg in node.args]
        kwargs = {kw.arg: self.eval(kw.value) for kw in node.keywords if kw.arg is not None}
        return self._apply(func, *args, **kwargs)

    @staticmethod
    def _apply(func: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        try:
            return func(*args, **kwargs)
        except ExpressionError:
            raise
        except Exception as error:
            raise ExpressionError(str(error) or type(error).__name__) from error


def _dollar_values(scope: ExpressionScope, now: datetime) -> dict[str, Any]:
    return {
        "json": wrap(scope.item.json_),
        "binary": wrap(scope.item.binary or {}),
        "item": scope.item_index,
        "node": NodeAccessor(scope.node_items),
        "now": now,
        "today": now.date(),
        "env": EnvAccessor(scope.env, scope.env_allowlist),
        "workflow": WorkflowInfo(id=scope.workflow_id, name=scope.workflow_name),
        "execution": ExecutionInfo(id=scope.execution_id),
        "params": wrap(scope.params),
        # `wrap`, not the raw dict: it is what makes `$vars['a']['b']` a safe walk
        # rather than an attribute reach into a live Python object.
        "vars": wrap(scope.variables),
    }


def evaluate(expression: str, scope: ExpressionScope | None = None) -> Any:
    """Evaluate one bare expression (no `{{ }}` braces) and return a plain
    Python value — the §6.7 native-type path."""
    scope = scope or ExpressionScope()
    source = expression.strip()
    if not source:
        raise ExpressionError("empty expression", expression)
    mangled = _mangle_dollars(source, expression)
    try:
        tree = ast.parse(mangled, mode="eval")
    except SyntaxError as error:
        raise ExpressionError(f"syntax error: {error.msg}", expression) from error
    _validate(tree, expression)
    now = scope.now or datetime.now(UTC)
    try:
        result = _Evaluator(_dollar_values(scope, now)).eval(tree.body)
    except ExpressionError as error:
        if error.expression is None:
            error.expression = expression
        raise
    return unwrap(result)
