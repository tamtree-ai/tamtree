"""T1.1 — taxonomy invariants.

The code table is a persisted contract (`runs.error` rows, SSE payloads,
support tickets), so these tests pin the properties every consumer relies on:
one category per code, retryability derived from the category and never set by
hand, and no tenant-facing sentence carrying our internals.
"""

import pytest
from tamtree_kernel.errors import (
    CODE_CATEGORIES,
    ErrorCategory,
    ErrorRecord,
    RunError,
    TamtreeRunError,
    category_of,
    classify,
    new_error_ref,
    sanitized_message,
)


def test_every_code_is_prefixed_with_its_category() -> None:
    for code, category in CODE_CATEGORIES.items():
        assert code.startswith(f"{category.value}."), code
        assert len(code.split(".")) == 2, code


def test_every_category_has_at_least_one_code() -> None:
    covered = set(CODE_CATEGORIES.values())
    assert covered == set(ErrorCategory)


@pytest.mark.parametrize("code", sorted(CODE_CATEGORIES))
def test_retryable_is_derived_from_category(code: str) -> None:
    error = RunError.of(code, "boom")
    assert error.category is CODE_CATEGORIES[code]
    assert error.retryable is (error.category is ErrorCategory.TRANSIENT)


def test_only_transient_is_retryable() -> None:
    retryable = {code for code in CODE_CATEGORIES if RunError.of(code, "x").retryable}
    assert retryable == {
        "transient.database",
        "transient.llm_provider",
        "transient.network",
        "transient.segment_stalled",
        # Knowledge indexing 1.1: the customer's vector store not answering.
        "transient.store_unreachable",
    }


def test_unknown_code_falls_back_to_its_prefix() -> None:
    # Forward compatibility: a newer worker's code still classifies on an
    # older reader, so an unseen `transient.*` is not treated as a platform bug.
    assert category_of("transient.something_new") is ErrorCategory.TRANSIENT
    assert category_of("workflow.something_new") is ErrorCategory.WORKFLOW


def test_uncategorizable_code_is_platform() -> None:
    assert category_of("nonsense") is ErrorCategory.PLATFORM
    assert category_of("gibberish.reason") is ErrorCategory.PLATFORM


def test_refs_are_unique_and_prefixed() -> None:
    refs = {new_error_ref() for _ in range(100)}
    assert len(refs) == 100
    assert all(ref.startswith("ERR-") for ref in refs)


def test_run_error_mints_its_own_ref() -> None:
    first = RunError.of("platform.unexpected", "boom")
    second = RunError.of("platform.unexpected", "boom")
    assert first.ref != second.ref


def test_sanitized_message_names_no_internals() -> None:
    ref = new_error_ref()
    for code in ("platform.schema_drift", "platform.unexpected"):
        message = sanitized_message(code, ref)
        assert ref in message
        assert "not caused by your workflow" in message
    transient = sanitized_message("transient.database", ref)
    assert "Re-running may succeed" in transient


def test_sanitized_run_error_carries_only_the_template() -> None:
    error = RunError.sanitized("platform.schema_drift")
    assert error.message == sanitized_message("platform.schema_drift", error.ref)
    assert error.retryable is False
    assert error.attempt == 1


def test_run_error_is_an_error_record() -> None:
    # Publish-time issues and run failures render through one shape (T4.1).
    error = RunError.of("workflow.invalid_definition", "bad", node_id="n1", field="prompt")
    assert isinstance(error, ErrorRecord)
    assert (error.node_id, error.field) == ("n1", "prompt")


def test_problem_details_follows_rfc_9457() -> None:
    error = RunError.of("resource.agent_unresolvable", "no published version", node_id="n2")
    problem = error.problem_details()
    assert problem["type"] == "tamtree:error:resource.agent_unresolvable"
    assert problem["detail"] == "no published version"
    assert problem["instance"] == error.ref
    assert problem["category"] == "resource"
    assert problem["node_id"] == "n2"
    assert "field" not in problem


def test_a_publish_issue_renders_without_an_instance() -> None:
    # T4.1: an `ErrorRecord` that never ran has no `ERR-` report to point at, so
    # `instance` — the one member `RunError` adds — must be absent rather than
    # empty. Everything the editor keys off is still there.
    record = ErrorRecord(
        code="workflow.invalid_definition",
        category=ErrorCategory.WORKFLOW,
        message="param 'prmpt' is not declared by manifest 'tamtree.agent'",
        node_id="n1",
        field="prmpt",
    )
    problem = record.problem_details()
    assert "instance" not in problem
    assert problem["type"] == "tamtree:error:workflow.invalid_definition"
    assert problem["category"] == "workflow"
    assert (problem["node_id"], problem["field"]) == ("n1", "prmpt")


def test_tamtree_run_error_carries_its_classification() -> None:
    exc = TamtreeRunError.of(
        "resource.agent_unresolvable", "agent 'writer' has no published version", node_id="n3"
    )
    assert exc.error.category is ErrorCategory.RESOURCE
    assert exc.error.retryable is False
    assert str(exc) == "agent 'writer' has no published version"
    assert exc.error.node_id == "n3"


def test_classify_keeps_the_refused_model_profile_through_the_chain() -> None:
    """B1: the banner links to the profile a provider refused, so the name has
    to survive the wrapping between the model call and the boundary."""
    deliberate = TamtreeRunError.of(
        "resource.model_access_denied", "refused", model_profile="Bedrock_Haiku"
    )
    try:
        try:
            raise deliberate
        except TamtreeRunError as cause:
            raise RuntimeError("graph wrapper") from cause
    except RuntimeError as wrapped:
        error = classify(wrapped, node_id="chat")
    assert error.model_profile == "Bedrock_Haiku"
    assert error.node_id == "chat"
    assert RunError.of("workflow.step_failed", "x").model_profile is None
