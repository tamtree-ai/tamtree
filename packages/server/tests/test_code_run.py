"""CN3 Run Code helpers (T1.4) — the fast, container-free half: log/error
sanitization (MC-8/ST-8) and Input Data resolution (MC-3/ST-3). The HTTP
endpoint's gates + execution are covered in test_studio_code.py."""

import pytest
from tamtree_server.code_run import resolve_inputs, sanitize_error, strip_control


@pytest.mark.code_security
def test_st_8_strip_control_removes_ansi_and_control_chars() -> None:
    # ST-8: ANSI colour + a raw control byte + a script-looking string — the
    # escapes/control chars go, the (inert) text stays for text-only rendering.
    dirty = "\x1b[31mred\x1b[0m\x07 <script>alert(1)</script>"
    assert strip_control(dirty) == "red <script>alert(1)</script>"


def test_sanitize_error_is_inert_and_capped() -> None:
    assert sanitize_error("\x1b[1mboom\x1b[0m") == "boom"
    assert sanitize_error("") == "code failed"
    assert len(sanitize_error("x" * 5000)) <= 601


def test_resolve_inputs_flattens_literals_and_expressions() -> None:
    inputs = resolve_inputs(
        [
            {"key": "a", "value": 5},
            {"key": "b", "value": '{{ $json["n"] }}'},
        ],
        sample_items=[{"json": {"n": 7}}],
        node_items={},
    )
    assert inputs == {"a": 5, "b": 7}


def test_resolve_inputs_rejects_duplicate_names() -> None:
    with pytest.raises(ValueError, match="can't share the name"):
        resolve_inputs(
            [{"key": "x", "value": 1}, {"key": "x", "value": 2}],
            sample_items=[{"json": {}}],
            node_items={},
        )


@pytest.mark.code_security
def test_st_3_resolve_inputs_cannot_reach_credential_material() -> None:
    # ST-3 (MC-3): there is no credentials accessor in the scope, so an Input
    # Data expression reaching for one fails with a plain-language error — it
    # can never resolve to a secret value.
    with pytest.raises(ValueError) as excinfo:
        resolve_inputs(
            [{"key": "leak", "value": '{{ $credentials["api_key"] }}'}],
            sample_items=[{"json": {}}],
            node_items={},
        )
    message = str(excinfo.value)
    assert "Input Data" in message
    assert "credentials" in message  # the refusal names the unknown variable
