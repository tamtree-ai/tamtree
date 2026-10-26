"""P1.7: HTTP Request node — once per input item, per-item resolution,
JSON/text response handling, only via ctx.http() (§17.3). P14 Phase 2 adds
binary in/out over that same seam."""

import httpx
import pytest
from tamtree_nodes import HttpRequestNode
from tamtree_plugin_sdk import BinaryRef, Item, StepExecutionError
from tamtree_plugin_sdk.testing import NodeTestKit

from ._contract import assert_matches_declaration


async def test_requests_once_per_input_item_with_per_item_url() -> None:
    kit = (
        NodeTestKit(HttpRequestNode())
        .inputs("main", [Item.model_validate({"json": {"id": n}}) for n in (1, 2)])
        .params(
            method="GET",
            url=lambda item: f"https://api.test/things/{item.json_['id']}" if item else "",
            on_error_status="continue",
        )
        .responses(
            [
                httpx.Response(200, json={"id": 1}),
                httpx.Response(404, text="missing"),
            ]
        )
    )
    outputs = await kit.run()
    assert [str(request.url) for request in kit.requests] == [
        "https://api.test/things/1",
        "https://api.test/things/2",
    ]
    bodies = [item.json_ for item in outputs["main"]]
    assert bodies[0]["status"] == 200
    assert bodies[0]["body"] == {"id": 1}
    assert bodies[1]["status"] == 404
    assert bodies[1]["body"] == "missing"
    assert_matches_declaration(HttpRequestNode, outputs)


async def test_sends_method_headers_query_and_json_body() -> None:
    kit = (
        NodeTestKit(HttpRequestNode())
        .params(
            method="POST",
            url="https://api.test/create",
            headers={"x-api-key": "k1"},
            query={"dry_run": "1"},
            body={"name": "Ada"},
        )
        .responses([httpx.Response(201, json={"ok": True})])
    )
    outputs = await kit.run()
    kit.assert_request(0, method="POST", url="https://api.test/create", json_body={"name": "Ada"})
    assert kit.requests[0].url.params["dry_run"] == "1"
    assert kit.requests[0].headers["x-api-key"] == "k1"
    assert [item.json_["status"] for item in outputs["main"]] == [201]


async def test_rejects_bad_url_and_method() -> None:
    kit = NodeTestKit(HttpRequestNode()).responses([])
    with pytest.raises(ValueError, match="url"):
        await kit.params(url=None).run()
    with pytest.raises(ValueError, match="unsupported HTTP method"):
        await kit.params(url="https://api.test", method="TRACE").run()


async def test_binary_response_is_stored_and_emitted_as_ref() -> None:
    png = b"\x89PNG\r\n\x1a\n" + b"pixels"
    kit = (
        NodeTestKit(HttpRequestNode())
        .params(method="GET", url="https://api.test/logo.png", response_format="binary")
        .responses([httpx.Response(200, content=png, headers={"content-type": "image/png"})])
    )
    # Build the context directly so the stored bytes stay inspectable.
    ctx = kit.context()
    outputs = await HttpRequestNode().execute(ctx)

    item = outputs["main"][0]
    assert item.json_["status"] == 200
    assert item.json_["headers"]["content-type"] == "image/png"
    assert "body" not in item.json_
    ref = (item.binary or {})["data"]
    assert isinstance(ref, BinaryRef)
    assert ref.mime_type == "image/png"
    assert ref.size_bytes == len(png)
    assert await ctx.get_binary(ref) == png


async def test_output_binary_property_names_the_attachment() -> None:
    kit = (
        NodeTestKit(HttpRequestNode())
        .params(
            url="https://api.test/clip.mp3",
            response_format="binary",
            output_binary_property="audio",
        )
        .responses(
            [httpx.Response(200, content=b"ID3song", headers={"content-type": "audio/mpeg"})]
        )
    )
    outputs = await HttpRequestNode().execute(kit.context())
    assert set(outputs["main"][0].binary or {}) == {"audio"}


async def test_sends_input_binary_as_request_body() -> None:
    ref = BinaryRef(
        id="b1",
        file_name="upload.bin",
        mime_type="application/octet-stream",
        size_bytes=5,
        storage_key="ws/w1/binary/b1",
    )
    item = Item.model_validate({"json": {}, "binary": {"file": ref}})
    kit = (
        NodeTestKit(HttpRequestNode())
        .inputs("main", [item])
        .params(method="POST", url="https://api.test/upload", binary_property="file")
        .responses([httpx.Response(201, json={"ok": True})])
    )
    ctx = kit.context()
    ctx._binaries[ref.storage_key] = b"bytes"  # seed the attachment the node will send
    await HttpRequestNode().execute(ctx)

    request = kit.requests[0]
    assert request.method == "POST"
    assert request.content == b"bytes"
    assert request.headers["content-type"] == "application/octet-stream"


async def test_missing_input_attachment_is_a_clear_error() -> None:
    kit = (
        NodeTestKit(HttpRequestNode())
        .inputs("main", [Item.model_validate({"json": {}})])
        .params(url="https://api.test/upload", binary_property="file")
        .responses([])
    )
    with pytest.raises(StepExecutionError, match="No 'file' file on the input item"):
        await kit.run()


# -- Phase 0: the URL's own query string, and error statuses -----------------

_SIGNED = (
    "https://bucket.s3.amazonaws.com/jobs/abc/out.mp4"
    "?X-Amz-Algorithm=AWS4-HMAC-SHA256&X-Amz-Credential=AKIA%2F20261018%2Fus-east-1"
    "&X-Amz-Expires=3600&X-Amz-Signature=deadbeef"
)


@pytest.mark.parametrize("query", [None, {}])
async def test_a_signed_url_keeps_its_query_string_when_the_field_is_empty(
    query: dict[str, str] | None,
) -> None:
    # httpx replaces a URL's query with `params=` even when it is `{}`; the
    # signed link then reached S3 as a bare path and was refused as anonymous.
    kit = (
        NodeTestKit(HttpRequestNode())
        .params(url=_SIGNED, query=query, response_format="binary")
        .responses([httpx.Response(200, content=b"mp4", headers={"content-type": "video/mp4"})])
    )
    await HttpRequestNode().execute(kit.context())
    assert str(kit.requests[0].url) == _SIGNED


async def test_the_query_field_merges_with_the_urls_query_and_wins_on_a_shared_name() -> None:
    kit = (
        NodeTestKit(HttpRequestNode())
        .params(url="https://api.test/search?a=1&shared=url", query={"b": "2", "shared": "field"})
        .responses([httpx.Response(200, json={})])
    )
    await kit.run()
    params = kit.requests[0].url.params
    assert params["a"] == "1"
    assert params["b"] == "2"
    assert params.get_list("shared") == ["field"]


async def test_an_error_status_in_binary_mode_fails_and_stores_nothing() -> None:
    xml = (
        "<?xml version='1.0'?><Error><Code>AccessDenied</Code>"
        "<Message>Access Denied</Message></Error>"
    )
    kit = (
        NodeTestKit(HttpRequestNode())
        .params(url=_SIGNED, response_format="binary", on_error_status="fail")
        .responses(
            [
                httpx.Response(
                    403,
                    text=xml,
                    headers={"content-type": "application/xml", "x-amz-request-id": "R1D"},
                )
            ]
        )
    )
    ctx = kit.context()
    with pytest.raises(StepExecutionError) as caught:
        await HttpRequestNode().execute(ctx)
    message = str(caught.value)
    assert "403" in message
    assert "AccessDenied" in message
    assert "x-amz-request-id: R1D" in message
    assert ctx._binaries == {}


async def test_a_step_saved_without_on_error_status_fails_on_403() -> None:
    # The params of a step saved before the setting existed: no key at all (O7).
    kit = (
        NodeTestKit(HttpRequestNode())
        .params(url="https://api.test/private")
        .responses([httpx.Response(403, text="forbidden")])
    )
    with pytest.raises(StepExecutionError, match="403"):
        await kit.run()


async def test_a_long_error_body_is_cut_to_300_characters() -> None:
    kit = (
        NodeTestKit(HttpRequestNode())
        .params(url="https://api.test/boom")
        .responses([httpx.Response(500, text="x" * 1000)])
    )
    with pytest.raises(StepExecutionError) as caught:
        await kit.run()
    assert "x" * 300 + "…" in str(caught.value)
    assert "x" * 301 not in str(caught.value)


@pytest.mark.parametrize("response_format", ["auto", "binary"])
async def test_continue_keeps_todays_output_shape(response_format: str) -> None:
    kit = (
        NodeTestKit(HttpRequestNode())
        .params(
            url="https://api.test/things/9",
            response_format=response_format,
            on_error_status="continue",
        )
        .responses([httpx.Response(404, json={"error": "missing"})])
    )
    outputs = await HttpRequestNode().execute(kit.context())
    item = outputs["main"][0]
    assert item.json_["status"] == 404
    if response_format == "auto":
        assert item.json_["body"] == {"error": "missing"}
    else:
        assert set(item.binary or {}) == {"data"}
    assert_matches_declaration(HttpRequestNode, outputs)


async def test_an_unknown_on_error_status_is_refused() -> None:
    kit = (
        NodeTestKit(HttpRequestNode())
        .params(url="https://api.test", on_error_status="ignore")
        .responses([])
    )
    with pytest.raises(ValueError, match="On error status"):
        await kit.run()


# -- R1: credential-backed auth ------------------------------------------------


async def test_credential_auth_injects_the_header_without_touching_the_flow() -> None:
    kit = (
        NodeTestKit(HttpRequestNode())
        .params(method="POST", url="https://api.test/generate", auth="credential")
        .credentials({"api_key": {"api_key": "sk-secret"}})
        .responses([httpx.Response(200, json={"ok": True})])
    )
    await kit.run()
    assert kit.requests[0].headers["authorization"] == "sk-secret"


async def test_credential_auth_honours_the_credential_header_name() -> None:
    kit = (
        NodeTestKit(HttpRequestNode())
        .params(url="https://api.test/things", auth="credential")
        .credentials({"api_key": {"api_key": "k1", "header_name": "x-api-key"}})
        .responses([httpx.Response(200, json={})])
    )
    await kit.run()
    assert kit.requests[0].headers["x-api-key"] == "k1"
    assert "authorization" not in kit.requests[0].headers


async def test_auth_none_is_unchanged_and_reads_no_credential() -> None:
    kit = (
        NodeTestKit(HttpRequestNode())
        .params(url="https://api.test/things", headers={"x-api-key": "typed"}, auth="none")
        .responses([httpx.Response(200, json={})])
    )
    await kit.run()  # no credential seeded: reading one would raise
    assert kit.requests[0].headers["x-api-key"] == "typed"


async def test_credential_auth_without_a_binding_is_a_clear_error() -> None:
    kit = (
        NodeTestKit(HttpRequestNode())
        .params(url="https://api.test/things", auth="credential")
        .responses([])
    )
    with pytest.raises(ValueError, match="no API key is attached"):
        await kit.run()


async def test_an_empty_credential_refuses_rather_than_sending_it_unauthenticated() -> None:
    kit = (
        NodeTestKit(HttpRequestNode())
        .params(url="https://api.test/things", auth="credential")
        .credentials({"api_key": {"api_key": "   "}})
        .responses([])
    )
    with pytest.raises(ValueError, match="API key is empty"):
        await kit.run()


async def test_a_header_colliding_with_the_credential_refuses_case_insensitively() -> None:
    kit = (
        NodeTestKit(HttpRequestNode())
        .params(
            url="https://api.test/things",
            headers={"AUTHORIZATION": "Bearer typed-by-hand"},
            auth="credential",
        )
        .credentials({"api_key": {"api_key": "sk-secret"}})
        .responses([])
    )
    with pytest.raises(ValueError, match="'AUTHORIZATION' is set under 'Headers'"):
        await kit.run()


async def test_a_non_colliding_header_survives_alongside_the_credential() -> None:
    kit = (
        NodeTestKit(HttpRequestNode())
        .params(
            url="https://api.test/things",
            headers={"Accept": "application/json"},
            auth="credential",
        )
        .credentials({"api_key": {"api_key": "k1", "header_name": "x-api-key"}})
        .responses([httpx.Response(200, json={})])
    )
    await kit.run()
    assert kit.requests[0].headers["accept"] == "application/json"
    assert kit.requests[0].headers["x-api-key"] == "k1"


async def test_the_credential_is_read_once_for_all_items() -> None:
    kit = (
        NodeTestKit(HttpRequestNode())
        .inputs("main", [Item.model_validate({"json": {"id": n}}) for n in (1, 2, 3)])
        .params(url="https://api.test/things", auth="credential")
        .credentials({"api_key": {"api_key": "k1"}})
        .responses([httpx.Response(200, json={}) for _ in range(3)])
    )
    ctx = kit.context()
    reads = 0
    original = ctx.credential

    async def counting(type_: str) -> dict[str, str]:
        nonlocal reads
        reads += 1
        return await original(type_)

    ctx.credential = counting  # type: ignore[method-assign]
    await HttpRequestNode().execute(ctx)
    assert reads == 1
    assert [request.headers["authorization"] for request in kit.requests] == ["k1"] * 3


# -- Step Workbench 1.4/1.5 (O4, D8) --------------------------------------------


def test_http_is_side_effecting_except_get_and_head() -> None:
    manifest = HttpRequestNode.manifest
    assert not manifest.is_side_effecting({"method": "GET"})
    assert not manifest.is_side_effecting({"method": "head"})
    assert not manifest.is_side_effecting({})  # the default method is GET
    assert manifest.is_side_effecting({"method": "POST"})
    # An expression could resolve to anything, so it stays guarded.
    assert manifest.is_side_effecting({"method": "{{ $json['verb'] }}"})


async def test_http_dry_run_builds_the_request_and_skips_the_call() -> None:
    kit = (
        NodeTestKit(HttpRequestNode())
        .params(
            method="POST",
            url="https://api.example.com/orders",
            query={"draft": "1"},
            headers={"X-Trace": "t"},
            body={"sku": "A-1"},
        )
        .responses([])
        .dry_run()
    )
    outputs = await kit.run()
    assert kit.requests == []
    assert outputs["main"][0].json_ == {"status": "dry_run", "headers": {}, "body": None}
    assert kit.sent is not None
    assert (kit.sent["method"], kit.sent["url"], kit.sent["query"]) == (
        "POST",
        "https://api.example.com/orders",
        {"draft": "1"},
    )
    assert kit.sent["body"] == {"sku": "A-1"}
    assert kit.sent["headers"]["x-trace"] == "t"
