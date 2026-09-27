"""§17.3 declarative templating rules — validated without executing anything."""

from urllib.parse import quote

import pytest
from tamtree_plugin_sdk.templating import (
    TemplateError,
    placeholders,
    render_template,
    validate_template,
)


def test_finds_placeholders_in_order() -> None:
    assert placeholders("{param.a}/{credential.b}/{param.c}") == [
        ("param", "a"),
        ("credential", "b"),
        ("param", "c"),
    ]


def test_a_plain_string_has_none() -> None:
    assert placeholders("https://api.test/x") == []


def test_an_unknown_namespace_is_refused() -> None:
    with pytest.raises(TemplateError, match="unknown placeholder namespace"):
        validate_template("{secret.api_key}")


@pytest.mark.parametrize("text", ["{param name}", "a { b", "a } b", "{param.a"])
def test_a_stray_brace_is_refused(text: str) -> None:
    """A typo must not pass through as literal text the author thinks was
    substituted."""
    with pytest.raises(TemplateError, match="stray"):
        validate_template(text)


def test_doubled_braces_escape_to_literals() -> None:
    validate_template("{{literal}}")  # accepted
    assert render_template("{{a}}", params={}) == "{a}"


def test_substitutes_params_and_credentials() -> None:
    rendered = render_template(
        "{param.project}:{credential.api_key}",
        params={"project": "acme"},
        credential={"api_key": "k"},
    )
    assert rendered == "acme:k"


def test_an_unresolved_placeholder_is_an_error_never_empty() -> None:
    with pytest.raises(TemplateError, match="never an empty string"):
        render_template("{param.missing}", params={})


def test_a_null_value_is_an_error_too() -> None:
    with pytest.raises(TemplateError, match="resolved to null"):
        render_template("{param.a}", params={"a": None})


@pytest.mark.parametrize(
    ("value", "expected"), [(7, "7"), (1.5, "1.5"), (True, "true"), (False, "false")]
)
def test_scalars_interpolate_unambiguously(value: object, expected: str) -> None:
    assert render_template("{param.a}", params={"a": value}) == expected


def test_a_structured_value_is_refused() -> None:
    """No silent `str(dict)` — a template that meant to take a field should say so."""
    with pytest.raises(TemplateError, match="no unambiguous"):
        render_template("{param.a}", params={"a": {"b": 1}})


@pytest.mark.parametrize("value", ["a\r\nb", "a\nb", "a\rb"])
def test_a_newline_in_a_value_is_refused_everywhere(value: str) -> None:
    with pytest.raises(TemplateError, match="newline"):
        render_template("{param.a}", params={"a": value})


def test_the_encoder_applies_to_values_only() -> None:
    """The caller picks the encoder for the position; literal text is the
    author's own and is never mangled."""
    rendered = render_template(
        "/things/{param.id}",
        params={"id": "a/b?c"},
        encode=lambda v: quote(v, safe=""),
    )
    assert rendered == "/things/a%2Fb%3Fc"


def test_where_appears_in_the_message() -> None:
    with pytest.raises(TemplateError, match=r"headers\['X-Key'\]"):
        render_template("{param.missing}", params={}, where="headers['X-Key']")
