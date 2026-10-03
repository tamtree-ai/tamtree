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
from functools import partial
from typing import Any, TypeGuard

from tamtree_plugin_sdk import Item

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

__all__ = [
    "MAX_EXPRESSION_NODES",
    "MAX_INT_BITS",
    "MAX_SEQUENCE_LEN",
    "ExpressionScope",
    "evaluate",
]

# H1: work budgets. An expression is evaluated on whatever thread asked — a
# webhook's ingress filter runs before any run exists — so one that computes
# `9 ** 9 ** 9` or `'x' * 10 ** 9` must be refused *before* the interpreter
# starts on it, not timed out afterwards. Each bound is far past anything a
# template or seed flow does (B3.3 runs them all through these limits).
#: Parsed-tree size. The longest expression in the shipped flows is well under 100.
MAX_EXPRESSION_NODES = 500
#: The largest integer an operator may produce (about 30,000 decimal digits).
MAX_INT_BITS = 100_000
#: The longest string or list an operator or method may produce (1 MB of text).
MAX_SEQUENCE_LEN = 1_000_000
#: `round(x, n)` with a huge negative `n` computes `10 ** -n` first.
_MAX_ROUND_DIGITS = 1_000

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
    # §6.7 `$node`: node id → port name → that port's items. Keyed by port all
    # the way down rather than carrying a second `node_port_items` map beside a
    # main-only one: two maps that have to agree is exactly how the two
    # implementations of one fact drift apart.
    node_items: Mapping[str, Mapping[str, Sequence[Item]]] = field(default_factory=dict)
    workflow_id: str = ""
    workflow_name: str = ""
    execution_id: str = ""
    # §17.13 `$execution.resume_url`: node id → resume URL of each webhook Wait
    # reachable after the evaluating step, minted before it ran.
    resume_urls: Mapping[str, str] = field(default_factory=dict)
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
    dunder/private attributes, `**` unpacking — and anything too big to
    evaluate within the H1 budget."""
    nodes = list(ast.walk(tree))
    if len(nodes) > MAX_EXPRESSION_NODES:
        raise ExpressionError(
            "this expression is too long to evaluate — split it across a few steps",
            expression,
        )
    for node in nodes:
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


#: How to describe a value to someone who has never written Python. Used only
#: in error copy — `_type_name` stays the technical name for the §6.7 messages
#: that talk about the expression surface itself.
_PLAIN_TYPES = {
    "dict": "a set of fields",
    "list": "a list",
    "str": "text",
    "int": "a number",
    "float": "a number",
    "bool": "true/false",
}


def _plain_type(value: Any) -> str:
    return _PLAIN_TYPES.get(_type_name(value), f"a {_type_name(value)}")


def _source(node: ast.expr) -> str:
    """The author's own text for a sub-expression.

    `ast.unparse` round-trips the parsed tree, so the `$` names come back
    mangled; putting them back is what makes the message quote something the
    author can find in their own parameter rather than an internal identifier.
    """
    try:
        return ast.unparse(node).replace(_DOLLAR_PREFIX, "$")
    except Exception:  # pragma: no cover - unparse handles every allowed node
        return "this value"


def _index_source(node: ast.Subscript) -> str:
    """The `['key']` / `[0]` step of a path, as written."""
    text = _source(node)
    base = _source(node.value)
    return text[len(base) :] if text.startswith(base) else text


def _missing_hint(base: str, whole: str) -> str:
    """What to do about a path step that came back empty.

    Two real possibilities and no way to tell them apart from here, so the
    hint names both: the upstream step did not produce it (a typo or a node
    that failed quietly), or it is genuinely optional and the expression
    needs to allow for that.
    """
    return (
        f"Check that an earlier step actually produces {base}. "
        f"If it can legitimately be missing, allow for it: {{{{ {whole} if {base} else '' }}}}."
    )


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
            operand = self.eval(node.operand)
            return self._operate(
                node,
                partial(_UNARY_OPS[type(node.op)], operand),
                [(node.operand, operand)],
            )
        if isinstance(node, ast.BinOp):
            left, right = self.eval(node.left), self.eval(node.right)
            _check_budget(type(node.op), left, right)
            return self._operate(
                node,
                partial(_BIN_OPS[type(node.op)], left, right),
                [(node.left, left), (node.right, right)],
            )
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
        if base is None:
            source = _source(node.value)
            raise ExpressionError(
                f"{source} is empty (null), so .{attr} cannot be read from it",
                hint=_missing_hint(source, _source(node)),
            )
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
        source = _source(node.value)
        index = _index_source(node)
        if base is None:
            # The forgiving-missing-key rule (§6.7) is what makes this the
            # single most common authoring failure: a typo or an absent field
            # anywhere in a path resolves to None quietly, and the *next* step
            # of the path is where it surfaces. So this message's whole job is
            # to name the step that came back empty rather than the one that
            # raised — "$json['data'] is empty", not "['items'] failed".
            raise ExpressionError(
                f"{source} is empty (null), so {index} cannot be read from it",
                hint=_missing_hint(source, _source(node)),
            )
        try:
            return base[key]
        except KeyError:
            return None  # missing keys resolve to None (§6.7)
        except IndexError:
            count = len(base) if hasattr(base, "__len__") else 0
            if count == 0:
                raise ExpressionError(
                    f"{source} is empty, so there is nothing at {index}",
                    hint=f"Check that an earlier step actually produces items in {source}.",
                ) from None
            raise ExpressionError(
                f"{source} has only {count} item{'' if count == 1 else 's'}, "
                f"so there is nothing at {index}",
                hint=f"Positions count from 0, so the last one is [{count - 1}].",
            ) from None
        except TypeError as error:
            message = self._subscript_type_message(base, key, source, index)
            raise ExpressionError(message) from error
        except ExpressionError:
            raise
        except Exception as error:
            raise ExpressionError(str(error)) from error

    @staticmethod
    def _subscript_type_message(base: Any, key: Any, source: str, index: str) -> str:
        """Why `base[key]` is the wrong shape, in the author's terms.

        The two cases worth separating are the ones authors actually hit:
        indexing a list by name (forgetting the `[0]` after a node that
        returns many items) and indexing a scalar at all.
        """
        if isinstance(base, SafeList | list) and not isinstance(key, int):
            return (
                f"{source} is a list, so {index} cannot be read from it — "
                f"pick one by position first, like {source}[0]{index}"
            )
        return f"{source} is {_plain_type(base)}, so {index} cannot be read from it"

    def _compare(self, node: ast.Compare) -> bool:
        left_node: ast.expr = node.left
        left = self.eval(left_node)
        for op, comparator in zip(node.ops, node.comparators, strict=True):
            right = self.eval(comparator)
            # `in`/`not in` read the *right* side as the container, so an empty
            # one there is the interesting operand — the generic "which side is
            # empty" answer covers both without a special case.
            if not self._operate(
                node,
                partial(_CMP_OPS[type(op)], left, right),
                [(left_node, left), (comparator, right)],
            ):
                return False
            left_node, left = comparator, right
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
        arg_nodes = [*node.args, *(kw.value for kw in node.keywords if kw.arg is not None)]
        args = [self.eval(arg) for arg in node.args]
        kwargs = {kw.arg: self.eval(kw.value) for kw in node.keywords if kw.arg is not None}
        values = [*args, *kwargs.values()]
        _check_call_budget(func, args, kwargs)
        return self._operate(
            node,
            partial(func, *args, **kwargs),
            list(zip(arg_nodes, values, strict=True)),
        )

    def _operate(
        self,
        node: ast.expr,
        run: Callable[[], Any],
        operands: list[tuple[ast.expr, Any]],
    ) -> Any:
        """Apply an operator or function, translating whatever it raises.

        Every arithmetic, comparison and function failure funnels through here
        for one reason: the overwhelmingly common cause is an operand that
        resolved to nothing, and the interpreter's account of that
        ("unsupported operand type(s) for +: 'NoneType' and 'int'") names types
        the author never wrote. Naming the *sub-expression* that came back
        empty turns it back into something they can go and fix.
        """
        try:
            return run()
        except ExpressionError:
            raise
        except Exception as error:
            for source_node, value in operands:
                if value is None:
                    source = _source(source_node)
                    raise ExpressionError(
                        f"{source} is empty (null), so {_source(node)} cannot be worked out",
                        hint=_missing_hint(source, _source(node)),
                    ) from error
            raise ExpressionError(str(error) or type(error).__name__) from error


def _is_int(value: Any) -> TypeGuard[int]:
    return isinstance(value, int) and not isinstance(value, bool)


def _length(value: Any) -> int | None:
    """The length of a string or list operand, None for anything else."""
    if isinstance(value, str | bytes | list | tuple | SafeList):
        return len(value)
    return None


def _too_big() -> ExpressionError:
    return ExpressionError(
        "this expression would produce a result too large to work with",
        hint="Check for a repeated or raised-to-a-power value that grows without limit.",
    )


def _check_budget(op: type[ast.operator], left: Any, right: Any) -> None:
    """H1: refuse an operation whose *result* would blow the budget, from the
    operands' sizes alone — nothing is computed first."""
    if op is ast.Pow and _is_int(left) and _is_int(right) and right > 0:
        if abs(left) > 1 and abs(left).bit_length() * right > MAX_INT_BITS:
            raise _too_big()
    elif op is ast.Mult:
        for sequence, count in ((left, right), (right, left)):
            length = _length(sequence)
            if length is not None and _is_int(count) and length * count > MAX_SEQUENCE_LEN:
                raise _too_big()
        if (
            _is_int(left)
            and _is_int(right)
            and abs(left).bit_length() + abs(right).bit_length() > MAX_INT_BITS
        ):
            raise _too_big()
    elif op is ast.Add:
        left_len, right_len = _length(left), _length(right)
        if (
            left_len is not None
            and right_len is not None
            and left_len + right_len > MAX_SEQUENCE_LEN
        ):
            raise _too_big()


def _check_call_budget(func: Any, args: list[Any], kwargs: dict[str, Any]) -> None:
    """H1: the two whitelisted calls that can amplify their input."""
    if func is round:
        digits = args[1] if len(args) > 1 else kwargs.get("ndigits")
        if _is_int(digits) and abs(digits) > _MAX_ROUND_DIGITS:
            raise _too_big()
        return
    owner = getattr(func, "__self__", None)
    if (
        isinstance(owner, str)
        and getattr(func, "__name__", "") == "replace"
        and len(args) >= 2
        and isinstance(args[0], str)
        and isinstance(args[1], str)
    ):
        old, new = args[0], args[1]
        limit = args[2] if len(args) > 2 and _is_int(args[2]) and args[2] >= 0 else None
        hits = owner.count(old) if old else len(owner) + 1
        if limit is not None:
            hits = min(hits, limit)
        if len(owner) + hits * max(0, len(new) - len(old)) > MAX_SEQUENCE_LEN:
            raise _too_big()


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
        "execution": ExecutionInfo(id=scope.execution_id, resume_urls=scope.resume_urls),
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
