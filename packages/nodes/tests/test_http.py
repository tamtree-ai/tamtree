"""P1.7: HTTP Request node — once per input item, per-item resolution,
JSON/text response handling, only via ctx.http() (§17.3). P14 Phase 2 adds
binary in/out over that same seam."""

import httpx
import pytest
from tamtree_nodes import HttpRequestNode
from tamtree_plugin_sdk import BinaryRef, Item
from tamtree_plugin_sdk.testing import NodeTestKit

from ._contract import assert_matches_declaration


async def test_requests_once_per_input_item_with_per_item_url() -> None:
    kit = (
        NodeTestKit(HttpRequestNode())
        .inputs("main", [Item.model_validate({"json": {"id": n}}) for n in (1, 2)])
        .params(
            method="GET",
            url=lambda item: f"https://api.test/things/{item.json_['id']}" if item else "",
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
    with pytest.raises(ValueError, match="no binary attachment 'file'"):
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
