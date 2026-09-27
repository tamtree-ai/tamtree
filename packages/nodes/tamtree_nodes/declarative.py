"""OC3 — the generic runtime that executes an `HttpOperationSpec` (§17.3).

The implementation half of the declarative tier: one spec, one executor, shared
by declarative knowledge sources and (later) declarative nodes. Building a second
near-identical executor per family is the duplication the two-tier model exists
to prevent, so this module is deliberately family-agnostic — it knows about HTTP,
pagination and record shapes, and nothing about what the records are for.

It lives in `packages/nodes` rather than `packages/kernel` because it *is* an
implementation: HTTP, parsing, retries. The SDK keeps the spec and the templating
rules, which have to be enforceable at validation time. `packages/engine` reaches
this only through the registry (import-linter Rule 4), like every other node
implementation.

Both consumers are now live: the declarative knowledge source (G5) and, since H6,
the declarative *node* on the canvas — the same executor, reached through the
engine's `DeclarativeNodeGate` seam rather than by a second implementation. The
only thing a node adds is the `{item.*}` namespace, which is opt-in per call
(`item=`), so a knowledge source cannot accidentally acquire it.
"""

import csv
import io
import json
import logging
from collections.abc import AsyncIterator, Callable, Iterable, Mapping
from typing import Any
from urllib.parse import quote, quote_plus, urlsplit, urlunsplit

from tamtree_plugin_sdk.http_client import SafeHttpClient, credential_auth_headers
from tamtree_plugin_sdk.manifest import HttpOperationSpec, HttpPaginationSpec
from tamtree_plugin_sdk.templating import (
    DEFAULT_NAMESPACES,
    NAMESPACE_ITEM,
    TemplateError,
    render_template,
)

__all__ = [
    "DeclarativeOperationError",
    "execute_operation",
    "execute_operation_for_items",
    "extract_records",
    "parse_records",
]

logger = logging.getLogger(__name__)

Record = dict[str, Any]


class DeclarativeOperationError(RuntimeError):
    """The operation could not be executed or its response could not be read."""


# -- request construction ------------------------------------------------------


def _render_url(
    spec: HttpOperationSpec,
    params: Mapping[str, Any],
    credential: dict[str, str],
    item: Mapping[str, Any] | None,
    namespaces: frozenset[str],
) -> str:
    """Render the URL template, encoding each position for what it is.

    Value substitution, not concatenation: the template is split into its
    components *first*, then each part is rendered with the encoder that
    position requires. A param carrying `../`, `?x=1` or `#frag` therefore lands
    as an opaque path segment instead of restructuring the request — and an item
    field, which is vendor data rather than author config, gets exactly the same
    treatment for exactly the same reason.
    """
    parts = urlsplit(spec.url)

    def render(text: str, encode: Callable[[str], str], where: str) -> str:
        return render_template(
            text,
            params=dict(params),
            credential=credential,
            item=item,
            encode=encode,
            where=where,
            namespaces=namespaces,
        )

    def opaque(value: str) -> str:
        return quote(value, safe="")

    # The authority is credential-free by validation; `quote(safe="")` also keeps
    # a param from smuggling a port, userinfo or a path into the host.
    netloc = render(parts.netloc, opaque, "url host")
    path = render(parts.path, opaque, "url path")
    query = render(parts.query, quote_plus, "url query")
    fragment = render(parts.fragment, opaque, "url fragment")
    return urlunsplit((parts.scheme, netloc, path, query, fragment))


def _render_mapping(
    template: Mapping[str, str],
    params: Mapping[str, Any],
    credential: dict[str, str],
    item: Mapping[str, Any] | None,
    namespaces: frozenset[str],
    *,
    where: str,
) -> dict[str, str]:
    """Render header/query names and values with no encoding.

    Deliberately unencoded: httpx encodes query values itself, and a header value
    is sent verbatim. The newline refusal in `render_template` is what makes that
    safe — encoding here as well would double-encode every query value.
    """

    def render(text: str, where: str) -> str:
        return render_template(
            text,
            params=dict(params),
            credential=credential,
            item=item,
            where=where,
            namespaces=namespaces,
        )

    rendered: dict[str, str] = {}
    for key, value in template.items():
        rendered[render(key, f"{where} name")] = render(value, f"{where}[{key!r}]")
    return rendered


def _render_body(
    value: Any,
    params: Mapping[str, Any],
    credential: dict[str, str],
    item: Mapping[str, Any] | None,
    namespaces: frozenset[str],
    where: str,
) -> Any:
    def render(text: str, where: str) -> str:
        return render_template(
            text,
            params=dict(params),
            credential=credential,
            item=item,
            where=where,
            namespaces=namespaces,
        )

    if isinstance(value, str):
        return render(value, where)
    if isinstance(value, dict):
        return {
            render(str(k), where): _render_body(
                v, params, credential, item, namespaces, f"{where}.{k}"
            )
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [
            _render_body(v, params, credential, item, namespaces, f"{where}[{i}]")
            for i, v in enumerate(value)
        ]
    return value


def _apply_auth(
    spec: HttpOperationSpec,
    credential: dict[str, str],
    headers: dict[str, str],
    query: dict[str, str],
) -> None:
    """Inject the credential where the spec says it goes.

    A missing field is an error for the same reason an unresolved placeholder is:
    an empty Authorization header produces an unauthenticated request the author
    believes is authenticated, and the 401 that follows points at the wrong thing.
    """
    auth = spec.auth
    if auth is None:
        return

    def field(name: str) -> str:
        value = credential.get(name, "")
        if not value:
            raise DeclarativeOperationError(
                f"auth: credential field {name!r} is missing or empty — refusing to send an "
                "unauthenticated request the spec declares as authenticated"
            )
        return value

    if auth.kind == "bearer":
        headers.update(credential_auth_headers("bearer", {"token": field(auth.credential_field)}))
    elif auth.kind == "basic":
        headers.update(
            credential_auth_headers(
                "basic_auth",
                {
                    "username": field(auth.credential_field),
                    "password": field(auth.password_field or "password"),
                },
            )
        )
    elif auth.kind == "header":
        headers[str(auth.name)] = field(auth.credential_field)
    else:  # query
        query[str(auth.name)] = field(auth.credential_field)


# -- response reading ----------------------------------------------------------


def extract_records(payload: Any, record_path: str | None, *, where: str = "response") -> Any:
    """Walk `record_path` (dot notation) into a decoded payload.

    A missing path is an error, not an empty result: "the API returned nothing"
    and "your `record_path` is wrong" are different problems, and collapsing them
    is how a misconfigured source looks like an empty one forever.

    The message names the keys that *are* there (H4). It is the difference
    between "error" and "you wrote `data.items`; the response has `results`" —
    the single most useful thing a declarative author can be told, and the reason
    it lives here rather than in the probe: the ingest path deserves it too.
    """
    if not record_path:
        return payload
    current = payload
    walked: list[str] = []
    for segment in record_path.split("."):
        walked.append(segment)
        if not isinstance(current, Mapping) or segment not in current:
            raise DeclarativeOperationError(
                f"{where}: record_path {record_path!r} does not resolve — "
                f"no {'.'.join(walked)!r} in the response ({_present_keys(current)})"
            )
        current = current[segment]
    return current


def _present_keys(value: Any, *, limit: int = 20) -> str:
    """What the author is actually looking at, where the walk stopped."""
    if isinstance(value, Mapping):
        keys = sorted(str(key) for key in value)
        if not keys:
            return "that object is empty"
        shown = keys[:limit]
        suffix = f", +{len(keys) - limit} more" if len(keys) > limit else ""
        return f"available keys there: {', '.join(shown)}{suffix}"
    if isinstance(value, list):
        return f"that position holds a list of {len(value)}, not an object"
    return f"that position holds {type(value).__name__}, not an object"


def parse_records(data: bytes, response_format: str, *, where: str = "response") -> list[Any]:
    """Decode a response body into records, per `HttpResponseSpec.format`.

    Shared with the ingest readers on purpose — `json`/`jsonl`/`csv` mean the same
    thing whether the bytes came from a declarative operation or an uploaded file,
    and two decoders that drift is a bug waiting to be reported as "the same file
    imports differently depending on where it came from".
    """
    if response_format == "bytes":
        return [data]
    if response_format == "text":
        return [data.decode("utf-8", errors="replace")]
    if response_format == "json":
        return [_load_json(data, where=where)]
    if response_format == "jsonl":
        records: list[Any] = []
        for number, line in enumerate(data.decode("utf-8", errors="replace").splitlines(), 1):
            if line.strip():
                records.append(_load_json(line.encode(), where=f"{where} line {number}"))
        return records
    if response_format == "csv":
        text = data.decode("utf-8-sig", errors="replace")
        return list(csv.DictReader(io.StringIO(text)))
    raise DeclarativeOperationError(f"{where}: unknown response format {response_format!r}")


def _load_json(data: bytes, *, where: str) -> Any:
    try:
        return json.loads(data.decode("utf-8", errors="replace") or "null")
    except json.JSONDecodeError as exc:
        raise DeclarativeOperationError(f"{where}: body is not valid JSON: {exc}") from exc


def _as_records(extracted: Any) -> list[Any]:
    """A `record_path` may land on a list or a single object; both are records."""
    if isinstance(extracted, list):
        return extracted
    if extracted is None:
        return []
    return [extracted]


# -- pagination ----------------------------------------------------------------


def _page_query(
    pagination: HttpPaginationSpec, page_index: int, cursor: str | None
) -> dict[str, str]:
    """The pagination parameters for one request, by mode."""
    extra: dict[str, str] = {}
    if pagination.mode == "page":
        extra[str(pagination.page_param)] = str(pagination.start_page + page_index)
    elif pagination.mode == "offset":
        extra[str(pagination.offset_param)] = str(page_index * pagination.page_size)
    elif pagination.mode == "cursor" and cursor:
        extra[str(pagination.cursor_param)] = cursor
    if pagination.mode != "none" and pagination.size_param:
        extra[pagination.size_param] = str(pagination.page_size)
    return extra


def _next_cursor(pagination: HttpPaginationSpec, payload: Any) -> str | None:
    """The cursor for the following page, or `None` when the walk is done.

    Unlike `record_path`, a missing cursor path is *not* an error — "no next
    cursor" is exactly how a cursor-paginated API says it reached the end.
    """
    current = payload
    for segment in str(pagination.cursor_path).split("."):
        if not isinstance(current, Mapping) or segment not in current:
            return None
        current = current[segment]
    return str(current) if current not in (None, "") else None


# -- execution -----------------------------------------------------------------


async def execute_operation(
    spec: HttpOperationSpec,
    *,
    params: Mapping[str, Any] | None = None,
    credential: dict[str, str] | None = None,
    item: Mapping[str, Any] | None = None,
    http: SafeHttpClient,
) -> AsyncIterator[Any]:
    """Run the operation, yielding one record per result.

    One request per page, walking until the mode says stop, a page yields no
    records, or `max_pages` is reached. Every request goes through the caller's
    `SafeHttpClient`, so the workspace egress policy and the SSRF controls apply —
    the declarative tier gets **no** private-range exception (§17.3).

    `item` is the §6.6 input item a declarative node is running for, and passing
    it is what admits `{item.*}` to the render (H6/D-H5). A caller that passes
    none gets the two namespaces every spec has, so a knowledge source cannot
    resolve an item placeholder even if its spec somehow carried one.
    """
    params = params or {}
    credential = credential or {}
    pagination = spec.pagination
    namespaces = DEFAULT_NAMESPACES | {NAMESPACE_ITEM} if item is not None else DEFAULT_NAMESPACES

    try:
        url = _render_url(spec, params, credential, item, namespaces)
        base_headers = _render_mapping(
            spec.headers, params, credential, item, namespaces, where="headers"
        )
        base_query = _render_mapping(
            spec.query, params, credential, item, namespaces, where="query"
        )
        body = (
            _render_body(spec.body, params, credential, item, namespaces, "body")
            if spec.body
            else None
        )
    except TemplateError as exc:
        raise DeclarativeOperationError(str(exc)) from exc
    _apply_auth(spec, credential, base_headers, base_query)

    cursor: str | None = None
    pages = 1 if pagination.mode == "none" else pagination.max_pages
    for page_index in range(pages):
        query = {**base_query, **_page_query(pagination, page_index, cursor)}
        response = await http.request(
            spec.method,
            url,
            headers=base_headers or None,
            params=query or None,
            json=body,
        )
        if response.status_code >= 400:
            raise DeclarativeOperationError(
                f"{spec.method} {url} returned {response.status_code}: {response.text[:200]!r}"
            )
        payload_records = parse_records(response.content, spec.response.format)
        if spec.response.format in ("text", "bytes"):
            for record in payload_records:
                yield record
            return  # unstructured bodies have no page shape to walk

        payload = payload_records[0] if spec.response.format == "json" else payload_records
        records = (
            _as_records(extract_records(payload, spec.response.record_path))
            if spec.response.format == "json"
            else payload_records
        )
        for record in records:
            yield record

        if pagination.mode == "none" or not records:
            return
        if pagination.mode == "cursor":
            cursor = _next_cursor(pagination, payload)
            if cursor is None:
                return
    logger.info(
        "declarative operation stopped at the max_pages limit (%d) for %s",
        pagination.max_pages,
        url,
    )


async def execute_operation_for_items(
    spec: HttpOperationSpec,
    *,
    items: Iterable[Mapping[str, Any]],
    params: Mapping[str, Any] | None = None,
    credential: dict[str, str] | None = None,
    http: SafeHttpClient,
) -> AsyncIterator[Any]:
    """§6.6 per-item execution: one operation per input item when `per_item`.

    When `per_item` is false the items are ignored and the operation runs once —
    the spec, not the caller, decides whether input fans out.

    An item reaches the templates as `{item.<field>}` and **only** that way (H6).
    It used to be merged into `params`, which meant an item field silently
    shadowed a declared param of the same name: the request an author read in the
    spec was not the request that went out, and nothing said so. Two namespaces
    cannot collide.
    """
    base = dict(params or {})
    if not spec.per_item:
        async for record in execute_operation(spec, params=base, credential=credential, http=http):
            yield record
        return
    for item in items:
        async for record in execute_operation(
            spec, params=base, credential=credential, item=item, http=http
        ):
            yield record
