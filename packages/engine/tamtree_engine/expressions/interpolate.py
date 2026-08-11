"""`{{ }}` tokenizer + interpolation (§6.7).

A parameter that is exactly one `{{ expr }}` keeps the expression's native
type (list/dict/number/bool/datetime); any surrounding text stringifies
every result into the string. `None` renders as "" in the interpolated
form (missing keys are forgiving, §6.7 — printing "None" into user copy
would not be). A `{{` with no closing `}}` stays literal text.
"""

from dataclasses import dataclass
from typing import Any

from tamtree_engine.expressions.errors import ExpressionError
from tamtree_engine.expressions.evaluator import ExpressionScope, _scan_string_end, evaluate

__all__ = ["resolve", "resolve_string"]


@dataclass(frozen=True)
class _Segment:
    text: str
    is_expression: bool


def _find_close(text: str, start: int) -> int:
    """Index of the closing `}}` from `start`, skipping string literals so
    a `"}}"` constant inside the expression does not end the token."""
    i = start
    while i < len(text) - 1:
        ch = text[i]
        if ch in {"'", '"'}:
            i = _scan_string_end(text, i)
        elif ch == "}" and text[i + 1] == "}":
            return i
        else:
            i += 1
    return -1


def _tokenize(text: str) -> list[_Segment]:
    segments: list[_Segment] = []
    literal_start = 0
    i = 0
    while True:
        opening = text.find("{{", i)
        if opening == -1:
            break
        closing = _find_close(text, opening + 2)
        if closing == -1:  # unmatched "{{" stays literal
            i = opening + 2
            continue
        if opening > literal_start:
            segments.append(_Segment(text[literal_start:opening], False))
        segments.append(_Segment(text[opening + 2 : closing], True))
        literal_start = i = closing + 2
    if literal_start < len(text):
        segments.append(_Segment(text[literal_start:], False))
    return segments


def resolve_string(text: str, scope: ExpressionScope | None = None) -> Any:
    """Resolve one string parameter: native type when the entire parameter
    is a single expression, otherwise the interpolated string."""
    segments = _tokenize(text)
    if not any(segment.is_expression for segment in segments):
        return text
    if len(segments) == 1 and segments[0].is_expression:
        return evaluate(segments[0].text, scope)
    parts: list[str] = []
    for segment in segments:
        if not segment.is_expression:
            parts.append(segment.text)
        else:
            value = evaluate(segment.text, scope)
            parts.append("" if value is None else str(value))
    return "".join(parts)


def _resolve_step(value: Any, scope: ExpressionScope | None, step: str) -> Any:
    """Resolve one entry of a container parameter, recording which one.

    A parameter is often a map or a list — Set's `fields`, HTTP's `headers` —
    and "the 'fields' parameter is wrong" is not a place to look when there are
    twelve of them. Building the path up as the recursion unwinds costs nothing
    on the success path and lands the author on the one row that failed.
    """
    try:
        return resolve(value, scope)
    except ExpressionError as error:
        error.field = step if error.field is None else f"{step}.{error.field}"
        raise


def resolve(value: Any, scope: ExpressionScope | None = None) -> Any:
    """Resolve `{{ }}` expressions anywhere inside a parameter value —
    strings directly, containers recursively, everything else untouched.
    This is what `ctx.param()` builds on (§6.6 parameter resolution)."""
    if isinstance(value, str):
        return resolve_string(value, scope)
    if isinstance(value, dict):
        return {key: _resolve_step(item, scope, str(key)) for key, item in value.items()}
    if isinstance(value, list):
        return [_resolve_step(item, scope, str(index)) for index, item in enumerate(value)]
    return value
