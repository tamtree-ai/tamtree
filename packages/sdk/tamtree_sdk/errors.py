"""Run-error taxonomy: the one vocabulary every layer names failures in.

A fault raised while executing a tenant's workflow is classified here into a
small closed set of `category.reason` codes. The category decides two things
that used to be decided ad hoc at each callsite:

- **retryability** — only `transient` is worth retrying; a deterministic
  config error retried three times is three identical failures, and an
  unclassified error is assumed deterministic (retrying an unknown bug is the
  failure mode this taxonomy exists to end);
- **blame** — `workflow`/`resource` are the tenant's to fix and carry full
  domain detail; `platform`/`transient` are ours and carry a sanitized
  sentence plus an `ERR-` reference that resolves to the operator-only detail
  record.

The module lives in the SDK (the bottom §20.2 layer) so engine, ai and server
share one vocabulary, and it classifies driver exceptions by *module name*
rather than by importing sqlalchemy/asyncpg/httpx — the SDK stays
dependency-thin and the engine never grows a DB import.

Codes are a persisted contract: they land in `runs.error` rows, SSE payloads
and support tickets. Treat the table as append-only.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field

from tamtree_sdk.ids import uuid7

__all__ = [
    "CODE_CATEGORIES",
    "ErrorCategory",
    "ErrorRecord",
    "RunError",
    "TamtreeRunError",
    "category_of",
    "new_error_ref",
    "sanitized_message",
]


class ErrorCategory(StrEnum):
    """Who a failure belongs to — and therefore whether retrying it can help."""

    WORKFLOW = "workflow"  # tenant-authored config is wrong
    RESOURCE = "resource"  # referenced entity missing/unpublished
    PLATFORM = "platform"  # our bug — never the tenant's fault
    TRANSIENT = "transient"  # infra hiccup — retry is meaningful


#: The closed code set. Extend **here** (append-only) and nowhere else: the
#: frontend degrades an unknown code to its category's copy, so adding one is a
#: single-file change.
CODE_CATEGORIES: dict[str, ErrorCategory] = {
    # tenant-authored definition problems
    "workflow.invalid_definition": ErrorCategory.WORKFLOW,
    "workflow.missing_agent_root": ErrorCategory.WORKFLOW,
    "workflow.invalid_expression": ErrorCategory.WORKFLOW,
    # referenced entities the tenant owns but that do not resolve
    "resource.agent_unresolvable": ErrorCategory.RESOURCE,
    "resource.flow_unpublished": ErrorCategory.RESOURCE,
    "resource.missing": ErrorCategory.RESOURCE,
    # our faults
    "platform.schema_drift": ErrorCategory.PLATFORM,
    "platform.worker_misconfigured": ErrorCategory.PLATFORM,
    "platform.unexpected": ErrorCategory.PLATFORM,
    # infra hiccups worth another attempt
    "transient.database": ErrorCategory.TRANSIENT,
    "transient.llm_provider": ErrorCategory.TRANSIENT,
    "transient.network": ErrorCategory.TRANSIENT,
}

#: Default when nothing matches. Non-retryable on purpose (D-E2).
UNCLASSIFIED_CODE = "platform.unexpected"

#: What a tenant is told when the fault is ours. The original exception text
#: never reaches this string for `platform`/`transient` codes — it lives in the
#: operator-only error report under the ref (D-E3).
_PLATFORM_MESSAGE = (
    "An internal error occurred while running this workflow. This is not caused "
    "by your workflow configuration. Ref: {ref}."
)
_TRANSIENT_MESSAGE = (
    "This run hit a temporary infrastructure problem and could not finish. It is "
    "not caused by your workflow configuration. Re-running may succeed. Ref: {ref}."
)


def category_of(code: str) -> ErrorCategory:
    """The category a code belongs to, derived from its prefix for codes the
    table does not know (forward compatibility: a newer worker's code still
    classifies correctly on an older reader)."""
    known = CODE_CATEGORIES.get(code)
    if known is not None:
        return known
    prefix = code.split(".", 1)[0]
    try:
        return ErrorCategory(prefix)
    except ValueError:
        return ErrorCategory.PLATFORM


def new_error_ref() -> str:
    """A fresh support handle: `ERR-<uuid7 hex>`.

    Time-ordered (uuid7) so refs sort by when they happened, and no new
    dependency for a ULID that would buy nothing over it.
    """
    return f"ERR-{uuid7().hex}"


def sanitized_message(code: str, ref: str) -> str:
    """The tenant-facing sentence for a fault that is not theirs."""
    category = category_of(code)
    template = _TRANSIENT_MESSAGE if category is ErrorCategory.TRANSIENT else _PLATFORM_MESSAGE
    return template.format(ref=ref)


class ErrorRecord(BaseModel):
    """One classified defect, addressed to whoever can act on it.

    Shared by run failures (`RunError`) and publish-time validation issues —
    the editor and the run banner render the same shape, so a flow that fails
    publish and a flow that fails at 3am speak one language.
    """

    code: str  # "category.reason", e.g. "platform.schema_drift"
    category: ErrorCategory
    message: str  # audience-appropriate sentence (D-E3)
    node_id: str | None = None  # workflow coordinates when known — lets the
    field: str | None = None  # editor highlight the failing node/param


class RunError(ErrorRecord):
    """An `ErrorRecord` that happened inside a run, so it has a support handle."""

    retryable: bool  # derived from category, materialized for the record
    ref: str = Field(default_factory=new_error_ref)  # resolves to error_reports (D-E7)
    attempt: int = 1  # the activity attempt this classification came from

    @classmethod
    def of(
        cls,
        code: str,
        message: str,
        *,
        ref: str | None = None,
        node_id: str | None = None,
        field: str | None = None,
        attempt: int = 1,
    ) -> RunError:
        """Build a `RunError` with category and retryability derived from the
        code — the only supported way to mint one, so the two can never
        disagree."""
        category = category_of(code)
        return cls(
            code=code,
            category=category,
            message=message,
            retryable=category is ErrorCategory.TRANSIENT,
            ref=ref or new_error_ref(),
            node_id=node_id,
            field=field,
            attempt=attempt,
        )

    @classmethod
    def sanitized(
        cls,
        code: str,
        *,
        ref: str | None = None,
        node_id: str | None = None,
        attempt: int = 1,
    ) -> RunError:
        """A platform/transient error carrying the fixed template message —
        never the original exception text (D-E3)."""
        handle = ref or new_error_ref()
        return cls.of(
            code,
            sanitized_message(code, handle),
            ref=handle,
            node_id=node_id,
            attempt=attempt,
        )

    def problem_details(self) -> dict[str, object]:
        """RFC 9457 Problem Details view for HTTP consumers: `code` becomes the
        `type` URN, `message` the `detail`, `ref` the `instance`."""
        problem: dict[str, object] = {
            "type": f"tamtree:error:{self.code}",
            "title": self.code,
            "detail": self.message,
            "instance": self.ref,
            "category": str(self.category),
        }
        if self.node_id is not None:
            problem["node_id"] = self.node_id
        if self.field is not None:
            problem["field"] = self.field
        return problem


class TamtreeRunError(Exception):
    """Raised by product code that already knows its classification.

    The one exception type worth raising deliberately: `resolve_agent` raising
    `resource.agent_unresolvable` beats returning half a config and letting the
    boundary guess. The activity boundary passes `.error` straight through.
    """

    def __init__(self, error: RunError) -> None:
        super().__init__(error.message)
        self.error = error

    @classmethod
    def of(
        cls,
        code: str,
        message: str,
        *,
        node_id: str | None = None,
        field: str | None = None,
    ) -> TamtreeRunError:
        return cls(RunError.of(code, message, node_id=node_id, field=field))
