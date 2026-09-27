"""OC3 — the declarative operation runtime (§17.3).

Two halves. The first covers what the runtime does: pagination modes, record
extraction, response formats, per-item fan-out. The second is the security
surface — templating is the only place a tenant's config becomes part of a
request, so the refusals matter more than the happy paths.
"""

import json
from typing import Any

import httpx
import pytest
from pydantic import ValidationError
from tamtree_nodes.declarative import (
    DeclarativeOperationError,
    execute_operation,
    execute_operation_for_items,
    extract_records,
    parse_records,
)
from tamtree_plugin_sdk.http_client import EgressPolicyError, SafeHttpClient
from tamtree_plugin_sdk.manifest import MAX_PAGES_CAP, HttpOperationSpec


class StubHttp:
    """Records requests and replays queued responses, in `SafeHttpClient`'s shape."""

    def __init__(self, responses: list[httpx.Response] | None = None) -> None:
        self._responses = list(responses or [])
        self.requests: list[dict[str, Any]] = []

    async def request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        self.requests.append({"method": method, "url": url, **kwargs})
        if self._responses:
            return self._responses.pop(0)
        return httpx.Response(200, json={"items": []})

    @property
    def queries(self) -> list[dict[str, str]]:
        return [request.get("params") or {} for request in self.requests]


def _spec(**fields: Any) -> HttpOperationSpec:
    """Built the way a real one arrives: validated from a mapping, as YAML gives it."""
    return HttpOperationSpec.model_validate(fields)


def _http(*responses: httpx.Response) -> SafeHttpClient:
    return StubHttp(list(responses))  # type: ignore[return-value]


async def _collect(spec: HttpOperationSpec, **kwargs: Any) -> list[Any]:
    return [record async for record in execute_operation(spec, **kwargs)]


def _page(items: list[Any], **extra: Any) -> httpx.Response:
    return httpx.Response(200, json={"data": {"items": items}, **extra})


# -- records and formats -------------------------------------------------------


async def test_extracts_records_at_a_dot_path() -> None:
    spec = _spec(url="https://api.test/x", response={"record_path": "data.items"})
    http = _http(_page([{"id": 1}, {"id": 2}]))
    assert await _collect(spec, http=http) == [{"id": 1}, {"id": 2}]


async def test_a_record_path_that_lands_on_an_object_yields_one_record() -> None:
    spec = _spec(url="https://api.test/x", response={"record_path": "data"})
    http = _http(httpx.Response(200, json={"data": {"id": 1}}))
    assert await _collect(spec, http=http) == [{"id": 1}]


async def test_a_missing_record_path_is_an_error_not_an_empty_result() -> None:
    """ "The API returned nothing" and "your record_path is wrong" must not look
    the same, or a misconfigured source stays silently empty forever."""
    spec = _spec(url="https://api.test/x", response={"record_path": "data.rows"})
    http = _http(_page([{"id": 1}]))
    with pytest.raises(DeclarativeOperationError, match=r"record_path 'data\.rows' does not"):
        await _collect(spec, http=http)


async def test_no_record_path_yields_the_whole_payload() -> None:
    spec = _spec(url="https://api.test/x")
    http = _http(httpx.Response(200, json=[{"id": 1}, {"id": 2}]))
    assert await _collect(spec, http=http) == [{"id": 1}, {"id": 2}]


async def test_an_http_error_is_surfaced_with_its_status() -> None:
    spec = _spec(url="https://api.test/x")
    http = _http(httpx.Response(403, text="nope"))
    with pytest.raises(DeclarativeOperationError, match="403"):
        await _collect(spec, http=http)


def test_parse_records_reads_each_format() -> None:
    assert parse_records(b'{"a": 1}', "json") == [{"a": 1}]
    assert parse_records(b'{"a": 1}\n{"a": 2}\n', "jsonl") == [{"a": 1}, {"a": 2}]
    assert parse_records(b"a,b\n1,2\n", "csv") == [{"a": "1", "b": "2"}]
    assert parse_records(b"hello", "text") == ["hello"]
    assert parse_records(b"\x00\x01", "bytes") == [b"\x00\x01"]


def test_parse_records_names_the_line_that_failed() -> None:
    with pytest.raises(DeclarativeOperationError, match="line 2"):
        parse_records(b'{"a": 1}\nnot json\n', "jsonl")


async def test_jsonl_and_csv_bodies_yield_one_record_each() -> None:
    spec = _spec(url="https://api.test/x", response={"format": "jsonl"})
    http = _http(httpx.Response(200, content=b'{"a": 1}\n{"a": 2}\n'))
    assert await _collect(spec, http=http) == [{"a": 1}, {"a": 2}]


async def test_text_and_bytes_bodies_yield_the_payload_unpaged() -> None:
    spec = _spec(
        url="https://api.test/x",
        response={"format": "text"},
        pagination={"mode": "page", "page_param": "p"},
    )
    http = _http(httpx.Response(200, content=b"plain"))
    assert await _collect(spec, http=http) == ["plain"]


def test_extract_records_is_reusable_on_its_own() -> None:
    assert extract_records({"a": {"b": [1]}}, "a.b") == [1]
    assert extract_records({"a": 1}, None) == {"a": 1}


# -- pagination ----------------------------------------------------------------


async def test_page_mode_walks_until_a_page_is_empty() -> None:
    spec = _spec(
        url="https://api.test/x",
        response={"record_path": "data.items"},
        pagination={"mode": "page", "page_param": "page", "size_param": "size", "page_size": 2},
    )
    http = _http(_page([{"id": 1}, {"id": 2}]), _page([{"id": 3}]), _page([]))
    assert await _collect(spec, http=http) == [{"id": 1}, {"id": 2}, {"id": 3}]
    assert [query["page"] for query in http.queries] == ["1", "2", "3"]  # type: ignore[attr-defined]
    assert http.queries[0]["size"] == "2"  # type: ignore[attr-defined]


async def test_offset_mode_advances_by_page_size() -> None:
    spec = _spec(
        url="https://api.test/x",
        response={"record_path": "data.items"},
        pagination={"mode": "offset", "offset_param": "from", "page_size": 10},
    )
    http = _http(_page([{"id": 1}]), _page([]))
    await _collect(spec, http=http)
    assert [query["from"] for query in http.queries] == ["0", "10"]  # type: ignore[attr-defined]


async def test_cursor_mode_follows_the_cursor_and_stops_when_it_is_absent() -> None:
    spec = _spec(
        url="https://api.test/x",
        response={"record_path": "data.items"},
        pagination={"mode": "cursor", "cursor_param": "after", "cursor_path": "next"},
    )
    http = _http(_page([{"id": 1}], next="abc"), _page([{"id": 2}]))
    assert await _collect(spec, http=http) == [{"id": 1}, {"id": 2}]
    assert http.queries[0] == {}  # type: ignore[attr-defined]
    assert http.queries[1] == {"after": "abc"}  # type: ignore[attr-defined]


async def test_none_mode_makes_exactly_one_request() -> None:
    spec = _spec(url="https://api.test/x", response={"record_path": "data.items"})
    http = _http(_page([{"id": 1}]), _page([{"id": 2}]))
    assert await _collect(spec, http=http) == [{"id": 1}]
    assert len(http.requests) == 1  # type: ignore[attr-defined]


async def test_max_pages_stops_the_walk() -> None:
    spec = _spec(
        url="https://api.test/x",
        response={"record_path": "data.items"},
        pagination={"mode": "page", "page_param": "p", "max_pages": 3},
    )
    http = _http(*[_page([{"id": n}]) for n in range(10)])
    assert len(await _collect(spec, http=http)) == 3


def test_max_pages_above_the_cap_is_refused_at_parse_time() -> None:
    """Refused where the author can see it, not silently clamped on a server."""
    with pytest.raises(ValidationError):
        _spec(
            url="https://api.test/x",
            pagination={"mode": "page", "page_param": "p", "max_pages": MAX_PAGES_CAP + 1},
        )


def test_a_pagination_mode_without_its_parameter_is_refused() -> None:
    with pytest.raises(ValidationError, match="requires cursor_param, cursor_path"):
        _spec(url="https://api.test/x", pagination={"mode": "cursor"})


# -- auth ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("auth", "credential", "expected_header"),
    [
        ({"kind": "bearer", "credential_field": "token"}, {"token": "t"}, "Bearer t"),
        ({"kind": "header", "name": "X-Key", "credential_field": "api_key"}, {"api_key": "k"}, "k"),
    ],
)
async def test_auth_is_injected_where_the_spec_says(
    auth: dict[str, Any], credential: dict[str, str], expected_header: str
) -> None:
    spec = _spec(url="https://api.test/x", auth=auth)
    http = _http(httpx.Response(200, json=[]))
    await _collect(spec, credential=credential, http=http)
    headers = http.requests[0]["headers"]  # type: ignore[attr-defined]
    assert expected_header in headers.values()


async def test_query_auth_lands_in_the_query() -> None:
    spec = _spec(
        url="https://api.test/x",
        auth={"kind": "query", "name": "key", "credential_field": "api_key"},
    )
    http = _http(httpx.Response(200, json=[]))
    await _collect(spec, credential={"api_key": "k"}, http=http)
    assert http.requests[0]["params"]["key"] == "k"  # type: ignore[attr-defined]


async def test_a_missing_credential_field_refuses_rather_than_sending_it_empty() -> None:
    """An empty Authorization header makes an unauthenticated request the author
    believes is authenticated; the 401 then points at the wrong thing."""
    spec = _spec(url="https://api.test/x", auth={"kind": "bearer"})
    with pytest.raises(DeclarativeOperationError, match="missing or empty"):
        await _collect(spec, credential={}, http=_http())


def test_a_named_auth_kind_without_a_name_is_refused() -> None:
    with pytest.raises(ValidationError, match="requires `name`"):
        _spec(url="https://api.test/x", auth={"kind": "header"})


# -- per-item execution (§6.6) -------------------------------------------------


async def test_per_item_runs_one_operation_per_item() -> None:
    """The item reaches the template as `{item.*}` — its own namespace (H6).

    It used to be merged into `params`, which meant an item field silently
    shadowed a declared param of the same name. Two namespaces cannot collide,
    so the request the author reads in the spec is the request that goes out.
    """
    spec = _spec(url="https://api.test/things/{item.id}", per_item=True)
    http = _http(httpx.Response(200, json=[{"n": 1}]), httpx.Response(200, json=[{"n": 2}]))
    records = [
        record
        async for record in execute_operation_for_items(
            spec, items=[{"id": "a"}, {"id": "b"}], http=http
        )
    ]
    assert records == [{"n": 1}, {"n": 2}]
    assert [request["url"] for request in http.requests] == [  # type: ignore[attr-defined]
        "https://api.test/things/a",
        "https://api.test/things/b",
    ]


async def test_a_param_is_not_shadowed_by_an_item_field_of_the_same_name() -> None:
    """The namespaces are separate, so both are reachable in one template."""
    spec = _spec(url="https://api.test/{param.id}/things/{item.id}", per_item=True)
    http = _http(httpx.Response(200, json=[{"n": 1}]))
    records = [
        record
        async for record in execute_operation_for_items(
            spec, items=[{"id": "item-1"}], params={"id": "param-1"}, http=http
        )
    ]
    assert records == [{"n": 1}]
    assert http.requests[0]["url"] == "https://api.test/param-1/things/item-1"  # type: ignore[attr-defined]


async def test_an_item_placeholder_without_a_value_is_an_error() -> None:
    """The unresolved-is-an-error rule reaches the item namespace too."""
    spec = _spec(url="https://api.test/things/{item.missing}", per_item=True)
    with pytest.raises(DeclarativeOperationError, match="has no value"):
        [
            record
            async for record in execute_operation_for_items(
                spec, items=[{"id": "a"}], http=_http(httpx.Response(200, json=[]))
            )
        ]


async def test_an_item_placeholder_is_refused_when_no_item_is_passed() -> None:
    """`execute_operation` without an item keeps the two namespaces every spec
    has, so a knowledge source cannot resolve one even by accident."""
    spec = _spec(url="https://api.test/things/{item.id}")
    with pytest.raises(DeclarativeOperationError, match="not available here"):
        await _collect(spec, http=_http(httpx.Response(200, json=[])))


async def test_without_per_item_the_items_are_ignored() -> None:
    """The spec decides whether input fans out, not the caller."""
    spec = _spec(url="https://api.test/x")
    http = _http(httpx.Response(200, json=[{"n": 1}]))
    records = [
        record
        async for record in execute_operation_for_items(
            spec, items=[{"id": "a"}, {"id": "b"}], http=http
        )
    ]
    assert records == [{"n": 1}]
    assert len(http.requests) == 1  # type: ignore[attr-defined]


# -- round trip ----------------------------------------------------------------


def test_a_spec_round_trips_through_serialization() -> None:
    """It will live in YAML inside a template package, so this is load-bearing."""
    spec = _spec(
        url="https://api.acme.example/v2/projects/{param.project}/tickets",
        method="POST",
        headers={"X-Trace": "{param.trace}"},
        query={"since": "{param.since}"},
        body={"filter": {"status": "{param.status}"}},
        auth={"kind": "bearer", "credential_field": "api_key"},
        pagination={"mode": "cursor", "cursor_param": "after", "cursor_path": "meta.next"},
        response={"format": "json", "record_path": "data.items"},
        per_item=True,
    )
    assert HttpOperationSpec.model_validate(json.loads(spec.model_dump_json())) == spec


def test_unknown_spec_keys_are_refused() -> None:
    with pytest.raises(ValidationError):
        HttpOperationSpec.model_validate({"url": "https://api.test/x", "retries": 3})


# =============================================================================
# Security suite — templating is where tenant config becomes part of a request.
# =============================================================================


async def test_a_param_cannot_add_a_path_segment() -> None:
    spec = _spec(url="https://api.test/things/{param.id}")
    http = _http(httpx.Response(200, json=[]))
    await _collect(spec, params={"id": "../../admin"}, http=http)
    assert http.requests[0]["url"] == "https://api.test/things/..%2F..%2Fadmin"  # type: ignore[attr-defined]


async def test_a_param_cannot_open_a_query_string_or_fragment() -> None:
    spec = _spec(url="https://api.test/things/{param.id}")
    http = _http(httpx.Response(200, json=[]))
    await _collect(spec, params={"id": "x?admin=1#frag"}, http=http)
    url = http.requests[0]["url"]  # type: ignore[attr-defined]
    assert url == "https://api.test/things/x%3Fadmin%3D1%23frag"
    assert "?" not in url and "#" not in url


async def test_a_param_cannot_redirect_the_host() -> None:
    spec = _spec(url="https://{param.host}/x")
    http = _http(httpx.Response(200, json=[]))
    await _collect(spec, params={"host": "evil.example/@api.test"}, http=http)
    assert http.requests[0]["url"] == "https://evil.example%2F%40api.test/x"  # type: ignore[attr-defined]


@pytest.mark.parametrize("injected", ["a\r\nX-Admin: 1", "a\nX-Admin: 1", "a\rb"])
async def test_crlf_in_a_param_is_refused(injected: str) -> None:
    spec = _spec(url="https://api.test/x", headers={"X-Trace": "{param.trace}"})
    with pytest.raises(DeclarativeOperationError, match="newline"):
        await _collect(spec, params={"trace": injected}, http=_http())


async def test_crlf_in_a_credential_is_refused_too() -> None:
    spec = _spec(url="https://api.test/x", headers={"X-Key": "{credential.api_key}"})
    with pytest.raises(DeclarativeOperationError, match="newline"):
        await _collect(spec, credential={"api_key": "k\r\nX-Admin: 1"}, http=_http())


def test_a_credential_in_the_url_host_is_refused_at_validation() -> None:
    """Refused before anything runs: a credential in the authority could be
    exfiltrated by pointing the request somewhere else."""
    with pytest.raises(ValidationError, match="scheme or host"):
        _spec(url="https://{credential.api_key}.evil.example/x")


def test_a_credential_in_the_url_scheme_is_refused_at_validation() -> None:
    with pytest.raises(ValidationError, match="scheme or host"):
        _spec(url="{credential.api_key}://api.test/x")


def test_a_credential_in_the_url_path_is_allowed() -> None:
    """Some APIs really do key by path segment; only the authority is forbidden."""
    spec = _spec(url="https://api.test/{credential.api_key}/x")
    assert spec.url.endswith("/x")


def test_an_unknown_placeholder_namespace_is_refused_at_validation() -> None:
    with pytest.raises(ValidationError, match="unknown placeholder namespace"):
        _spec(url="https://api.test/{secret.api_key}")


def test_a_stray_brace_is_refused_rather_than_passed_through() -> None:
    """`{param name}` is a typo, not a literal — passing it through would send
    text the author believes was substituted."""
    with pytest.raises(ValidationError, match="stray"):
        _spec(url="https://api.test/{param name}")


async def test_a_literal_brace_can_be_escaped() -> None:
    """The encoder applies to substituted *values*, not to the author's own
    literal text — so an escaped brace reaches the wire as they wrote it."""
    spec = _spec(url="https://api.test/{{literal}}")
    http = _http(httpx.Response(200, json=[]))
    await _collect(spec, http=http)
    assert http.requests[0]["url"] == "https://api.test/{literal}"  # type: ignore[attr-defined]


async def test_a_brace_arriving_in_a_value_is_encoded_not_re_parsed() -> None:
    """The other half of that rule: a value is data, so its braces are escaped
    and can never become a placeholder on a second pass."""
    spec = _spec(url="https://api.test/things/{param.id}")
    http = _http(httpx.Response(200, json=[]))
    await _collect(spec, params={"id": "{credential.api_key}"}, http=http)
    assert http.requests[0]["url"] == (  # type: ignore[attr-defined]
        "https://api.test/things/%7Bcredential.api_key%7D"
    )


async def test_an_unresolved_param_is_an_error_never_an_empty_string() -> None:
    spec = _spec(url="https://api.test/things/{param.id}")
    with pytest.raises(DeclarativeOperationError, match="has no value"):
        await _collect(spec, params={}, http=_http())


async def test_an_unresolved_credential_field_is_an_error() -> None:
    spec = _spec(url="https://api.test/x", headers={"X-Key": "{credential.api_key}"})
    with pytest.raises(DeclarativeOperationError, match="has no value"):
        await _collect(spec, credential={}, http=_http())


async def test_body_templates_are_rendered_and_validated() -> None:
    spec = _spec(
        url="https://api.test/x",
        method="POST",
        body={"filter": {"status": "{param.status}"}, "limit": 10},
    )
    http = _http(httpx.Response(200, json=[]))
    await _collect(spec, params={"status": "open"}, http=http)
    assert http.requests[0]["json"] == {"filter": {"status": "open"}, "limit": 10}  # type: ignore[attr-defined]


async def test_the_declarative_tier_gets_no_private_range_exception() -> None:
    """Not a stub: the real client, so this asserts the policy rather than a mock
    of it. A code-tier plugin can be granted `block_private=False`; a declarative
    spec never is (§17.3)."""
    spec = _spec(url="http://169.254.169.254/latest/meta-data/")
    with pytest.raises(EgressPolicyError, match="blocked"):
        await _collect(spec, http=SafeHttpClient(block_private=True))


async def test_a_param_cannot_reach_a_private_host_either() -> None:
    spec = _spec(url="http://{param.host}/x")
    with pytest.raises(EgressPolicyError, match="blocked"):
        await _collect(spec, params={"host": "127.0.0.1"}, http=SafeHttpClient(block_private=True))
