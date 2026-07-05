"""§6.7 expression language: `{{ }}` interpolation over a safe, allowlist-
walked Python expression subset. Public surface:

- `resolve(value, scope)` — resolve any parameter value (what `ctx.param` uses)
- `resolve_string(text, scope)` — one string parameter
- `evaluate(expression, scope)` — one bare expression, native-type result
- `ExpressionScope` — the values `$json $binary $item $node …` resolve against
- `ExpressionError` — every failure, carrying `{code, expression, message}`
"""

from tamtree_engine.expressions.errors import ExpressionError
from tamtree_engine.expressions.evaluator import ExpressionScope, evaluate
from tamtree_engine.expressions.interpolate import resolve, resolve_string

__all__ = [
    "ExpressionError",
    "ExpressionScope",
    "evaluate",
    "resolve",
    "resolve_string",
]
