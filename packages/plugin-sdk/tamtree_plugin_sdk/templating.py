"""§17.3 Declarative-tier templating — `{param.x}` / `{credential.y}` substitution.

This is the security surface of the declarative tier, so it lives beside the spec
that declares it rather than beside the runtime that executes it: a second
implementation of these rules is the failure mode to prevent, and the rules must
be enforceable at *validation* time, before anything is executed.

The normative rules (§17.3):

- `{param.<name>}` interpolates a validated config param; `{credential.<field>}`
  interpolates a decrypted credential field. `{{` and `}}` are literal braces.
- Substitution is **value substitution, never string concatenation into a URL**.
  Callers pass the encoder appropriate to the position — path segments are
  percent-encoded with nothing safe, so a param cannot introduce a path segment,
  a query string or a fragment.
- An unresolved or unknown placeholder is an **error, never an empty string**. A
  silently empty credential field would mean an unauthenticated request the
  author believes is authenticated.
- CR and LF in a substituted value are rejected outright, wherever they appear —
  header injection is the obvious case, but there is no position where a newline
  arriving from config is intended.
- `{credential.*}` is forbidden in a URL's scheme or host, so a credential cannot
  be exfiltrated by pointing the request somewhere else.
- `{item.<field>}` interpolates a field of the **input item** being processed
  (§6.6 `per_item`), and is valid **only where the caller opts in** — a
  declarative node's operation, and nowhere else (D-H5). Which namespaces are in
  scope is part of the security surface, so it is a `namespaces=` argument here
  rather than a runtime condition: a `KnowledgeSourceSpec` has no input item, and
  a spec that references one is refused at validation time with the rest.

  One dot level in v1: `{item.user}` resolves, `{item.user.id}` is refused rather
  than silently missing. Deep paths need a path grammar (and an answer for lists)
  that the `{param.x}` namespace never needed; deferring is honest, and refusing
  loudly is what keeps the deferral from being discovered in production.
"""

import re
from collections.abc import Callable, Iterator, Mapping
from typing import Final, Literal

__all__ = [
    "DEFAULT_NAMESPACES",
    "KNOWN_NAMESPACES",
    "NAMESPACE_CREDENTIAL",
    "NAMESPACE_ITEM",
    "NAMESPACE_PARAM",
    "TemplateError",
    "placeholders",
    "render_template",
    "validate_template",
]

NAMESPACE_PARAM: Final = "param"
NAMESPACE_CREDENTIAL: Final = "credential"
NAMESPACE_ITEM: Final = "item"

# What a caller gets unless it asks for more. `item` is deliberately absent: the
# two families that embed an operation today (knowledge sources, dropdowns) have
# no input item, so admitting it by default would make the one spec that *does*
# have one indistinguishable from the ones that do not.
DEFAULT_NAMESPACES: Final[frozenset[str]] = frozenset({NAMESPACE_PARAM, NAMESPACE_CREDENTIAL})
# Every namespace this module can interpret. A placeholder outside this set is
# malformed wherever it appears; one inside it but outside the caller's
# `namespaces` is well-formed but out of scope — different mistakes, different
# messages, because "you typoed" and "not here" send an author to different places.
KNOWN_NAMESPACES: Final[frozenset[str]] = DEFAULT_NAMESPACES | {NAMESPACE_ITEM}

# `{{`/`}}` escape a literal brace; otherwise a brace must open a placeholder.
_TOKEN = re.compile(r"\{\{|\}\}|\{([A-Za-z_][A-Za-z0-9_]*)\.([A-Za-z0-9_.-]+)\}")

Namespace = Literal["param", "credential", "item"]


class TemplateError(ValueError):
    """A template is malformed, or a value it needs is missing or unsafe."""


def _segments(
    text: str, *, where: str, namespaces: frozenset[str]
) -> Iterator[tuple[str, tuple[str, str] | None]]:
    """Yield `(literal, placeholder_or_None)` pairs, refusing anything malformed.

    A stray `{` or `}` outside a placeholder is an error rather than a literal:
    silently passing one through would let a typo like `{param.name}` written as
    `{param name}` reach the wire as text an author believes was substituted.
    """
    position = 0
    for match in _TOKEN.finditer(text):
        literal = text[position : match.start()]
        _refuse_stray_braces(literal, where=where)
        token = match.group(0)
        if token == "{{":
            yield literal + "{", None
        elif token == "}}":
            yield literal + "}", None
        else:
            namespace, name = match.group(1), match.group(2)
            _check_namespace(namespace, token, where=where, namespaces=namespaces)
            if namespace == NAMESPACE_ITEM and "." in name:
                raise TemplateError(
                    f"{where}: {token} walks into the item — only one level is supported "
                    f"in v1. Map the value onto a top-level field in the response, or use "
                    f"a code-tier node."
                )
            yield literal, (namespace, name)
        position = match.end()
    tail = text[position:]
    _refuse_stray_braces(tail, where=where)
    yield tail, None


def _check_namespace(namespace: str, token: str, *, where: str, namespaces: frozenset[str]) -> None:
    if namespace not in KNOWN_NAMESPACES:
        raise TemplateError(
            f"{where}: unknown placeholder namespace {namespace!r} in {token!r} — "
            f"expected one of {sorted(KNOWN_NAMESPACES)}"
        )
    if namespace not in namespaces:
        raise TemplateError(
            f"{where}: {token} is not available here — {namespace!r} placeholders are "
            f"valid only in a declarative node's operation, which is the only spec with "
            f"an input item. Available here: {sorted(namespaces)}."
        )


def _refuse_stray_braces(literal: str, *, where: str) -> None:
    for brace in ("{", "}"):
        if brace in literal:
            raise TemplateError(
                f"{where}: stray {brace!r} outside a placeholder — write a literal brace as "
                f"{brace * 2!r}, or fix the placeholder to the form {{param.name}}"
            )


def placeholders(
    text: str,
    *,
    where: str = "template",
    namespaces: frozenset[str] = DEFAULT_NAMESPACES,
) -> list[tuple[str, str]]:
    """Every `(namespace, name)` the template references, in order."""
    return [
        found
        for _, found in _segments(text, where=where, namespaces=namespaces)
        if found is not None
    ]


def validate_template(
    text: str,
    *,
    where: str = "template",
    namespaces: frozenset[str] = DEFAULT_NAMESPACES,
) -> None:
    """Raise `TemplateError` if the template is malformed. No values needed."""
    placeholders(text, where=where, namespaces=namespaces)


def render_template(
    text: str,
    *,
    params: dict[str, object],
    credential: dict[str, str] | None = None,
    item: Mapping[str, object] | None = None,
    encode: Callable[[str], str] | None = None,
    where: str = "template",
    namespaces: frozenset[str] = DEFAULT_NAMESPACES,
) -> str:
    """Substitute values into `text`, encoding each with `encode`.

    `encode` is the caller's contract with this function: pass
    `quote(safe="")` for a URL path segment, `quote_plus` for a raw query
    string, and nothing for a header or a query *value* the HTTP client will
    encode itself. Getting that choice wrong is what turns substitution back
    into concatenation, so it is explicit rather than guessed here.

    `item` carries the input item's JSON payload for `{item.<field>}`, and is
    read only when the caller also admitted `item` to `namespaces` — so a caller
    that passes values but forgets the namespace gets the refusal, not a silent
    substitution.
    """
    credential = credential or {}
    out: list[str] = []
    for literal, found in _segments(text, where=where, namespaces=namespaces):
        out.append(literal)
        if found is None:
            continue
        namespace, name = found
        source: Mapping[str, object]
        if namespace == NAMESPACE_PARAM:
            source = params
        elif namespace == NAMESPACE_CREDENTIAL:
            source = credential
        else:
            source = item or {}
        if name not in source:
            raise TemplateError(
                f"{where}: {{{namespace}.{name}}} has no value — "
                f"an unresolved placeholder is an error, never an empty string"
            )
        value = source[name]
        if value is None:
            raise TemplateError(f"{where}: {{{namespace}.{name}}} resolved to null")
        rendered = value if isinstance(value, str) else _scalar(value, where=where, name=name)
        if "\r" in rendered or "\n" in rendered:
            raise TemplateError(
                f"{where}: {{{namespace}.{name}}} contains a newline — refused (header injection)"
            )
        out.append(encode(rendered) if encode is not None else rendered)
    return "".join(out)


def _scalar(value: object, *, where: str, name: str) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int | float):
        return str(value)
    raise TemplateError(
        f"{where}: {name!r} is a {type(value).__name__}, which has no unambiguous "
        "string form — templates interpolate scalars only"
    )
