"""`{{ }}` tokenizer + interpolation (§6.7).

A parameter that is exactly one `{{ expr }}` keeps the expression's native
type (list/dict/number/bool/datetime); any surrounding text stringifies
every result into the string. `None` renders as "" in the interpolated
form (missing keys are forgiving, §6.7 — printing "None" into user copy
would not be). A `{{` with no closing `}}` stays literal text.
"""

from dataclasses import dataclass
from typing import Any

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


def resolve(value: Any, scope: ExpressionScope | None = None) -> Any:
    """Resolve `{{ }}` expressions anywhere inside a parameter value —
    strings directly, containers recursively, everything else untouched.
    This is what `ctx.param()` builds on (§6.6 parameter resolution)."""
    if isinstance(value, str):
        return resolve_string(value, scope)
    if isinstance(value, dict):
        return {key: resolve(item, scope) for key, item in value.items()}
    if isinstance(value, list):
        return [resolve(item, scope) for item in value]
    return value
