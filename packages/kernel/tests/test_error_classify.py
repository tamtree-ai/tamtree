"""T1.2 — `classify()` against fabricated driver exceptions.

The classifier matches on `type(exc).__module__` strings so the SDK never
imports sqlalchemy/asyncpg/httpx; these tests spoof `__module__` for the same
reason. The real driver types are pinned separately in `packages/server`,
where they are already a dependency.
"""

import pytest
from tamtree_kernel.errors import (
    ErrorCategory,
    RunError,
    TamtreeRunError,
    classify,
    exception_chain,
)


def _driver_error(module: str, name: str, message: str = "boom") -> Exception:
    """An exception that looks, to the classifier, like the real driver's."""
    cls: type[Exception] = type(name, (Exception,), {"__module__": module})
    return cls(message)


def _incident_chain() -> Exception:
    """The 2026-08-03 incident's exact shape: asyncpg's UndefinedColumnError
    wrapped by sqlalchemy's adapter and re-raised as a ProgrammingError whose
    text carries the SQL and its parameters."""
    inner = _driver_error(
        "asyncpg.exceptions",
        "UndefinedColumnError",
        "column at.allow_autonomous does not exist",
    )
    adapted = _driver_error(
        "sqlalchemy.dialects.postgresql.asyncpg",
        "AsyncAdapt_asyncpg_dbapi",
        "column at.allow_autonomous does not exist",
    )
    outer = _driver_error(
        "sqlalchemy.exc",
        "ProgrammingError",
        "(asyncpg.exceptions.UndefinedColumnError) column at.allow_autonomous "
        "does not exist\n[SQL: SELECT at.tool_id, at.allow_autonomous FROM "
        "agent_tools at WHERE at.agent_id = $1]\n[parameters: ('agent-1',)]",
    )
    try:
        try:
            try:
                raise inner
            except Exception as first:
                raise adapted from first
        except Exception as second:
            raise outer from second
    except Exception as raised:
        return raised


# -- the motivating incident ------------------------------------------------


def test_incident_chain_is_schema_drift() -> None:
    error = classify(_incident_chain())
    assert error.code == "platform.schema_drift"
    assert error.category is ErrorCategory.PLATFORM
    assert error.retryable is False


def test_incident_message_leaks_no_sql() -> None:
    error = classify(_incident_chain())
    lowered = error.message.lower()
    for leak in ("select", "agent_tools", "allow_autonomous", "parameters", "$1"):
        assert leak not in lowered, error.message
    assert error.ref in error.message


# -- chain walking ----------------------------------------------------------


def test_exception_chain_is_outermost_first() -> None:
    chain = exception_chain(_incident_chain())
    assert [type(exc).__name__ for exc in chain] == [
        "ProgrammingError",
        "AsyncAdapt_asyncpg_dbapi",
        "UndefinedColumnError",
    ]


def test_exception_chain_follows_implicit_context() -> None:
    # `raise X` inside an `except Y` block sets __context__, not __cause__.
    try:
        try:
            raise _driver_error("asyncpg.exceptions", "UndefinedTableError")
        except Exception:
            raise RuntimeError("while loading the crew")  # noqa: B904 — __context__ is the point
    except RuntimeError as raised:
        assert classify(raised).code == "platform.schema_drift"


def test_exception_chain_survives_a_cycle() -> None:
    first = RuntimeError("a")
    second = RuntimeError("b")
    first.__cause__ = second
    second.__cause__ = first
    assert len(exception_chain(first)) == 2


def test_innermost_cause_wins_over_the_wrapper() -> None:
    # sqlalchemy's wrapper alone would read as `platform.unexpected`; the
    # asyncpg cause underneath is what actually says "schema drift".
    assert classify(_incident_chain()).code == "platform.schema_drift"


# -- the code table ---------------------------------------------------------


@pytest.mark.parametrize(
    ("module", "name", "code"),
    [
        ("asyncpg.exceptions", "UndefinedColumnError", "platform.schema_drift"),
        ("asyncpg.exceptions", "UndefinedTableError", "platform.schema_drift"),
        ("asyncpg.exceptions", "UndefinedFunctionError", "platform.schema_drift"),
        ("sqlalchemy.exc", "OperationalError", "transient.database"),
        ("sqlalchemy.exc", "InterfaceError", "transient.database"),
        ("asyncpg.exceptions", "TooManyConnectionsError", "transient.database"),
        ("asyncpg.exceptions", "CannotConnectNowError", "transient.database"),
        ("sqlalchemy.exc", "IntegrityError", "platform.unexpected"),
        ("sqlalchemy.exc", "ProgrammingError", "platform.unexpected"),
        ("httpx", "ConnectTimeout", "transient.network"),
        ("httpx", "ReadTimeout", "transient.network"),
        ("httpx", "ConnectError", "transient.network"),
        ("aiohttp.client_exceptions", "ClientConnectorError", "transient.network"),
        ("httpx", "HTTPStatusError", "platform.unexpected"),
    ],
)
def test_driver_exceptions_classify(module: str, name: str, code: str) -> None:
    assert classify(_driver_error(module, name)).code == code


@pytest.mark.parametrize("exc", [TypeError("x"), KeyError("y"), ValueError("z"), Exception("q")])
def test_unclassified_defaults_to_platform_unexpected(exc: Exception) -> None:
    error = classify(exc)
    assert error.code == "platform.unexpected"
    assert error.retryable is False  # D-E2: never retry an unknown determinism


def test_builtin_timeout_is_transient() -> None:
    assert classify(TimeoutError("slow")).code == "transient.network"


# -- hints and deliberate classifications -----------------------------------


def test_pydantic_validation_of_a_flow_snapshot_is_the_tenants() -> None:
    # Real ValidationErrors come from the Rust core, hence `pydantic_core`.
    exc = _driver_error("pydantic_core._pydantic_core", "ValidationError")
    assert classify(exc, hint="flow_definition").code == "workflow.invalid_definition"


def test_pydantic_validation_without_the_hint_is_ours() -> None:
    exc = _driver_error("pydantic_core._pydantic_core", "ValidationError")
    assert classify(exc).code == "platform.unexpected"


def test_the_real_pydantic_validation_error_matches() -> None:
    # Pins the module string against the installed pydantic, not our guess.
    from pydantic import BaseModel, ValidationError

    class _Model(BaseModel):
        count: int

    with pytest.raises(ValidationError) as raised:
        _Model.model_validate({"count": "not a number"})
    assert classify(raised.value, hint="flow_definition").code == "workflow.invalid_definition"


def test_tamtree_run_error_passes_through() -> None:
    raised = TamtreeRunError.of(
        "resource.agent_unresolvable", "agent 'writer' has no published version", node_id="n1"
    )
    error = classify(raised, attempt=3)
    assert error.code == "resource.agent_unresolvable"
    assert error.message == "agent 'writer' has no published version"
    assert error.node_id == "n1"
    assert error.attempt == 3


def test_tamtree_run_error_wins_from_inside_a_chain() -> None:
    try:
        try:
            raise TamtreeRunError.of("resource.flow_unpublished", "publish flow X first")
        except TamtreeRunError as inner:
            raise RuntimeError("wrapped") from inner
    except RuntimeError as raised:
        assert classify(raised).code == "resource.flow_unpublished"


# -- our own egress refusals ------------------------------------------------
#
# These import the real classes rather than spoofing `__module__`: the
# classifier matches them by name, so a rename must break loudly here instead
# of silently dropping every egress refusal back to `platform.unexpected`.


def test_egress_policy_refusal_is_the_tenants_not_ours() -> None:
    from tamtree_plugin_sdk.http_client import EgressPolicyError

    error = classify(EgressPolicyError("host 'fal.run' is not on the egress allowlist"))
    assert error.code == "workflow.egress_blocked"
    assert error.category is ErrorCategory.WORKFLOW
    # WORKFLOW keeps the sentence, which is the whole point: it names the host.
    assert error.message == "host 'fal.run' is not on the egress allowlist"
    assert error.retryable is False


def test_an_oversized_response_is_the_tenants_too() -> None:
    from tamtree_plugin_sdk.http_client import ResponseTooLargeError

    error = classify(ResponseTooLargeError("response exceeded max size of 26214400 bytes"))
    assert error.code == "workflow.response_too_large"
    assert error.category is ErrorCategory.WORKFLOW
    assert "26214400" in error.message


def test_an_unresolvable_host_stays_transient_under_the_wrapper() -> None:
    # `_resolve_host` converts `gaierror` into an `EgressPolicyError`, but the
    # cause survives and innermost-wins picks it — DNS that failed once is
    # worth retrying, unlike a policy refusal that will refuse identically.
    import socket

    from tamtree_plugin_sdk.http_client import EgressPolicyError

    try:
        try:
            raise socket.gaierror("Name or service not known")
        except socket.gaierror as inner:
            raise EgressPolicyError("could not resolve host 'vendor.example'") from inner
    except EgressPolicyError as raised:
        error = classify(raised)
    assert error.code == "transient.network"
    assert error.retryable is True


# -- messages by audience ---------------------------------------------------


def test_tenant_facing_categories_keep_their_detail() -> None:
    raised = TamtreeRunError.of("workflow.missing_agent_root", "crew flow f1 has no Agent root")
    assert classify(raised).message == "crew flow f1 has no Agent root"


def test_our_categories_are_sanitized_with_a_ref() -> None:
    error = classify(_driver_error("sqlalchemy.exc", "IntegrityError", "duplicate key ws-secret"))
    assert "ws-secret" not in error.message
    assert error.ref in error.message


def test_the_caller_can_pin_the_ref_and_attempt() -> None:
    error = classify(TypeError("x"), ref="ERR-fixed", attempt=2, node_id="n7")
    assert error == RunError(
        code="platform.unexpected",
        category=ErrorCategory.PLATFORM,
        message=error.message,
        retryable=False,
        ref="ERR-fixed",
        node_id="n7",
        attempt=2,
    )
