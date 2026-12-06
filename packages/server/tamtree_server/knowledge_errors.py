"""The coded errors an ingest raises, written for the person reading the
document's error, not for an operator (knowledge indexing 1.1).

A failed ingest's message lands in `kb_documents.error`, which Studio shows
beside the document. Before this, most failures were bare `RuntimeError`s, the
activity boundary classified them `platform.unexpected`, and every one read
"An internal error occurred while running this workflow": wrong about whose
fault it was, and about the word "workflow". Each failure a user can act on now
carries a knowledge-specific code (in `tamtree_kernel.errors`, under the usual
`workflow.`/`resource.`/`transient.` prefix), so the boundary keeps its
sentence.

`as_knowledge_error` translates the exceptions that other packages raise and
cannot code themselves: the chunker's own `DocumentTooLargeError` and
`RecordMappingError`, a store's typed refusals from the plugin SDK, and a
vector-store client's own HTTP errors, which are matched by module and status
so the server never imports a plugin.
"""

from __future__ import annotations

from tamtree_kernel.errors import TamtreeRunError, exception_chain
from tamtree_plugin_sdk.knowledge_provider import StoreUnavailableError

__all__ = [
    "CONTENT_MISSING",
    "DOCUMENT_TOO_LARGE",
    "EMBEDDING_DRIFT",
    "PII_DETECTOR_MISSING",
    "PROFILE_MISSING",
    "RECORD_MAPPING",
    "SOURCE_KIND_MISSING",
    "STORE_AUTH_FAILED",
    "STORE_UNREACHABLE",
    "UNSUPPORTED_TYPE",
    "as_knowledge_error",
    "knowledge_error",
]

EMBEDDING_DRIFT = "workflow.embedding_drift"
DOCUMENT_TOO_LARGE = "workflow.document_too_large"
UNSUPPORTED_TYPE = "workflow.unsupported_type"
RECORD_MAPPING = "workflow.record_mapping"
PROFILE_MISSING = "resource.embedding_profile_missing"
SOURCE_KIND_MISSING = "resource.knowledge_source_missing"
CONTENT_MISSING = "resource.content_missing"
PII_DETECTOR_MISSING = "resource.pii_detector_missing"
STORE_AUTH_FAILED = "resource.store_auth_failed"
STORE_UNREACHABLE = "transient.store_unreachable"

#: The vector-store client libraries whose HTTP errors carry a `status_code`.
_STORE_CLIENTS = ("qdrant_client", "opensearchpy")


def knowledge_error(code: str, message: str) -> TamtreeRunError:
    """A coded ingest failure. One spelling, so every raise site reads alike."""
    return TamtreeRunError.of(code, message)


def as_knowledge_error(error: BaseException) -> TamtreeRunError | None:
    """The coded failure for an exception an ingest raised, or `None` to leave
    it to the kernel's classifier (a timeout, a database error, our own bug).

    An error that is already a `TamtreeRunError` anywhere in its chain is left
    alone: whoever coded it knew more than this does."""
    chain = exception_chain(error)
    if any(isinstance(link, TamtreeRunError) for link in chain):
        return None
    for link in chain:
        name = type(link).__name__
        if name == "DocumentTooLargeError":
            return knowledge_error(DOCUMENT_TOO_LARGE, str(link))
        if name == "RecordMappingError":
            return knowledge_error(RECORD_MAPPING, str(link))
        if isinstance(link, StoreUnavailableError):
            return knowledge_error(STORE_UNREACHABLE, str(link))
    for link in chain:
        coded = _store_client_error(link)
        if coded is not None:
            return coded
    return None


def _store_client_error(link: BaseException) -> TamtreeRunError | None:
    """A Qdrant or OpenSearch client error, read by its HTTP status.

    401/403 is the connection's credentials, the user's to fix. 5xx, 429 and a
    failure with no status at all (the client never got an answer) are the
    store being unavailable, which another attempt may get past. Any other 4xx
    is a request we built wrong, so it stays `platform.unexpected`."""
    if type(link).__module__.split(".", 1)[0] not in _STORE_CLIENTS:
        return None
    status = getattr(link, "status_code", None)
    if not isinstance(status, int):
        return knowledge_error(
            STORE_UNREACHABLE, "the vector store did not answer; it may be down or unreachable"
        )
    if status in (401, 403):
        return knowledge_error(
            STORE_AUTH_FAILED,
            f"The vector store refused this knowledge base's connection (HTTP {status})."
            " Check the connection's credentials and permissions, then re-ingest.",
        )
    if status == 429 or status >= 500:
        return knowledge_error(
            STORE_UNREACHABLE, f"the vector store answered HTTP {status}; it may be overloaded"
        )
    return None
