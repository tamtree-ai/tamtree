"""§17.13 Cloud Function node, end to end over the `https` provider: the
envelope a function receives, the items its reply becomes, and the sentence
each refusal carries."""

import io
import json
from typing import Any

import httpx
import pytest
from tamtree_nodes import CloudFunctionNode
from tamtree_nodes.cloud_function import parse_reply
from tamtree_nodes.functions import AwsLambdaProvider, HttpsFunctionProvider
from tamtree_plugin_sdk import (
    AwsCredentials,
    BinaryRef,
    FunctionTrustError,
    Item,
    NodeConfigurationError,
    StepExecutionError,
)
from tamtree_plugin_sdk.standard_webhooks import generate_secret, verify
from tamtree_plugin_sdk.testing import NodeContract, NodeTestKit

SECRET = generate_secret()
CONNECTION = {"https_function": {"url": "https://fn.example.com/run", "signing_secret": SECRET}}


def _kit(*responses: httpx.Response, items: int = 1) -> NodeTestKit:
    return (
        NodeTestKit(CloudFunctionNode())
        .inputs("main", [Item.model_validate({"json": {"n": n}}) for n in range(items)])
        .credentials(CONNECTION)
        .function_providers(HttpsFunctionProvider())
        .params(provider="https")
        .responses(list(responses))
    )


class TestCloudFunctionNodeContract(NodeContract):
    def make_node(self) -> CloudFunctionNode:
        return CloudFunctionNode()

    def make_context(self):  # type: ignore[no-untyped-def]
        return _kit(httpx.Response(200, json=[])).context()

    def make_suspending_kit(self, kind):  # type: ignore[no-untyped-def]
        if kind == "callback":
            return _kit(httpx.Response(202)).params(wait_for="callback")
        return _kit(
            httpx.Response(202, headers={"location": "/jobs/1"}),
            httpx.Response(200, json={"items": [{"json": {"rows": 1}}]}),
        ).params(wait_for="polling")

    def resume_event(self):  # type: ignore[no-untyped-def]
        from datetime import UTC, datetime

        from tamtree_plugin_sdk import ResumeEvent

        body = json.dumps({"items": [{"json": {"done": True}}]}).encode()
        return ResumeEvent(
            body=body, content_type="application/json", received_at=datetime.now(UTC)
        )


async def test_sends_the_envelope_and_returns_the_reply_items() -> None:
    kit = _kit(httpx.Response(200, json={"items": [{"json": {"total": 3}}], "logs": ["ok"]}))
    kit.params(input_data=[{"key": "threshold", "value": 0.8}])
    outputs = await kit.run()

    (request,) = kit.requests
    envelope = json.loads(request.content)
    assert envelope["v"] == 1
    assert envelope["items"] == [{"json": {"n": 0}}]
    assert envelope["inputs"] == {"threshold": 0.8}
    assert envelope["run"]["step_id"] == "node_test"
    assert envelope["idempotency_key"] == request.headers["idempotency-key"]
    assert verify(SECRET, dict(request.headers), request.content)
    assert [item.json_ for item in outputs["main"]] == [{"total": 3}]


async def test_the_envelope_says_whether_the_run_is_a_test() -> None:
    live = _kit(httpx.Response(200, json=[]))
    await live.run()
    trial = _kit(httpx.Response(200, json=[])).run_mode("test")
    await trial.run()
    assert json.loads(live.requests[0].content)["run"]["mode"] == "live"
    assert json.loads(trial.requests[0].content)["run"]["mode"] == "test"


async def test_the_provider_is_told_a_test_call_is_one() -> None:
    seen: list[bool] = []

    class Recording(HttpsFunctionProvider):
        async def invoke(self, conn, ref, call):  # type: ignore[no-untyped-def]
            seen.append(call.test)
            return await super().invoke(conn, ref, call)

    for mode in ("live", "test"):
        kit = _kit(httpx.Response(200, json=[])).function_providers(Recording()).run_mode(mode)
        await kit.params(mode="raw", body={}).run()
    assert seen == [False, True]


async def test_a_blank_function_calls_the_connection_url_itself() -> None:
    kit = _kit(httpx.Response(200, json=[]))
    await kit.run()
    assert str(kit.requests[0].url) == "https://fn.example.com/run"


async def test_one_call_carries_every_item_by_default() -> None:
    kit = _kit(httpx.Response(200, json=[]), items=3)
    await kit.run()
    assert len(kit.requests) == 1
    assert len(json.loads(kit.requests[0].content)["items"]) == 3


async def test_per_item_makes_one_call_each_with_distinct_keys() -> None:
    kit = _kit(*(httpx.Response(200, json=[{"i": n}]) for n in range(3)), items=3)
    kit.params(batch="per_item")
    outputs = await kit.run()
    assert len(kit.requests) == 3
    assert len({r.headers["idempotency-key"] for r in kit.requests}) == 3
    assert sorted(item.json_["i"] for item in outputs["main"]) == [0, 1, 2]


async def test_the_same_call_gets_the_same_key() -> None:
    """A retry after a lost reply must look like the same call to the function."""
    first, second = _kit(httpx.Response(200, json=[])), _kit(httpx.Response(200, json=[]))
    await first.run()
    await second.run()
    assert (
        first.requests[0].headers["idempotency-key"]
        == second.requests[0].headers["idempotency-key"]
    )


async def test_the_call_cap_refuses_before_anything_is_sent() -> None:
    kit = _kit(items=5).params(batch="per_item", max_invocations=2)
    with pytest.raises(NodeConfigurationError, match="would make 5 calls"):
        await kit.run()
    assert kit.requests == []


async def test_raw_mode_sends_the_body_as_built() -> None:
    kit = _kit(httpx.Response(200, json={"echo": "hi"})).params(mode="raw", body={"message": "hi"})
    outputs = await kit.run()
    assert json.loads(kit.requests[0].content) == {"message": "hi"}
    assert [item.json_ for item in outputs["main"]] == [{"echo": "hi"}]


async def test_fire_and_forget_passes_the_items_on() -> None:
    kit = _kit(httpx.Response(202)).params(wait_for="nothing")
    outputs = await kit.run()
    assert [item.json_ for item in outputs["main"]] == [{"n": 0}]


async def test_a_failed_function_is_a_step_failure_with_its_excerpt() -> None:
    kit = _kit(httpx.Response(500, text="KeyError: 'order_id'"))
    with pytest.raises(StepExecutionError, match="KeyError: 'order_id'"):
        await kit.run()


async def test_an_error_in_the_envelope_fails_the_step() -> None:
    kit = _kit(httpx.Response(200, json={"error": {"message": "no such order"}}))
    with pytest.raises(StepExecutionError, match="no such order"):
        await kit.run()


async def test_an_error_with_logs_points_at_the_logs() -> None:
    reply = {"error": {"message": "self-check failed"}, "logs": ["face leaves the safe area"]}
    kit = _kit(httpx.Response(200, json=reply))
    with pytest.raises(StepExecutionError, match=r"self-check failed \(see this step's Logs"):
        await kit.run()


async def test_an_error_without_logs_has_no_logs_hint() -> None:
    kit = _kit(httpx.Response(200, json={"error": {"message": "no such order"}}))
    with pytest.raises(StepExecutionError) as caught:
        await kit.run()
    assert "Logs" not in str(caught.value)


async def test_a_rejection_keeps_the_function_s_code_and_retryable() -> None:
    # A3: stick-stage's self-check failure. Its own code reaches the sentence and
    # the exception, and its `retryable: false` stops the step re-running a
    # three-minute render to get the same answer.
    reply = {
        "error": {
            "message": "self-check found 1 error(s)",
            "code": "check-failed",
            "retryable": False,
        }
    }
    kit = _kit(httpx.Response(200, json=reply))
    with pytest.raises(StepExecutionError) as caught:
        await kit.run()
    assert "reported an error [check-failed]: self-check found 1 error(s)" in str(caught.value)
    assert (caught.value.code, caught.value.retryable) == ("check-failed", False)


async def test_an_error_that_does_not_say_keeps_the_retry_budget() -> None:
    # `EnvelopeError.retryable` defaults to false, but a function that never set
    # it has been getting retries all along; only an explicit answer changes that.
    kit = _kit(httpx.Response(200, json={"error": {"message": "no such order"}}))
    with pytest.raises(StepExecutionError) as caught:
        await kit.run()
    assert (caught.value.code, caught.value.retryable) == (None, True)
    assert "[" not in str(caught.value)


async def test_findings_reach_the_step_on_a_rejection() -> None:
    # B2: the detail behind a one-line error arrives as data, not JSON-in-logs.
    reply = {
        "error": {"message": "self-check found 1 error(s)", "code": "check-failed"},
        "findings": [
            {"level": "info", "message": "35.0 s long", "check": "length"},
            {
                "level": "error",
                "message": "june's face leaves the safe area",
                "check": "faces-safe",
                "path": "items[0].json.skit.beats[10]",
                "at": {"frame": 940, "time_s": 31.33},
            },
        ],
    }
    kit = _kit(httpx.Response(200, json=reply))
    with pytest.raises(StepExecutionError):
        await kit.run()
    assert kit._last_context is not None
    assert kit._last_context.findings == [
        {"level": "info", "message": "35.0 s long", "check": "length"},
        {
            "level": "error",
            "message": "june's face leaves the safe area",
            "check": "faces-safe",
            "path": "items[0].json.skit.beats[10]",
            "at": {"frame": 940, "time_s": 31.33},
        },
    ]


async def test_warnings_reach_the_step_on_a_success_too() -> None:
    reply = {
        "items": [{"json": {"ok": True}}],
        "findings": [{"level": "warning", "message": "long"}],
    }
    kit = _kit(httpx.Response(200, json=reply))
    await kit.run()
    assert kit._last_context is not None
    assert kit._last_context.findings == [{"level": "warning", "message": "long"}]


class TestCheckFirst:
    """C2: a check-only call before (or instead of) the real one."""

    async def test_a_clean_check_then_the_real_call(self) -> None:
        check = {"checked": True, "findings": [{"level": "warning", "message": "long"}]}
        real = {
            "items": [{"json": {"ok": True}}],
            # The same rule again in the real call: shown once, not twice.
            "findings": [
                {"level": "warning", "message": "long"},
                {"level": "info", "message": "rendered"},
            ],
        }
        kit = _kit(httpx.Response(200, json=check), httpx.Response(200, json=real))
        kit.params(check_first="before")
        outputs = await kit.run()
        assert [item.json_ for item in outputs["main"]] == [{"ok": True}]
        first, second = (json.loads(r.content) for r in kit.requests)
        assert first["check_only"] is True
        assert "check_only" not in second
        # Different calls, so a deduplicating function can't hand one the other's answer.
        assert (
            kit.requests[0].headers["idempotency-key"] != kit.requests[1].headers["idempotency-key"]
        )
        assert kit._last_context is not None
        assert kit._last_context.findings == [
            {"level": "warning", "message": "long"},
            {"level": "info", "message": "rendered"},
        ]

    async def test_only_check_passes_the_items_on_unchanged(self) -> None:
        kit = _kit(httpx.Response(200, json={"checked": True, "findings": []}), items=2)
        kit.params(check_first="only")
        outputs = await kit.run()
        assert len(kit.requests) == 1
        assert [item.json_ for item in outputs["main"]] == [{"n": 0}, {"n": 1}]

    async def test_an_error_finding_stops_the_step_before_the_real_call(self) -> None:
        check = {
            "checked": True,
            "findings": [
                {"level": "error", "message": "beat b11: june leaves the safe area"},
                {"level": "error", "message": "beat b12 has 41 words"},
            ],
        }
        kit = _kit(httpx.Response(200, json=check))
        kit.params(check_first="before")
        with pytest.raises(StepExecutionError) as caught:
            await kit.run()
        assert len(kit.requests) == 1
        assert (caught.value.code, caught.value.retryable) == ("check-failed", False)
        assert "june leaves the safe area (+1 more)" in str(caught.value)
        assert kit._last_context is not None
        assert kit._last_context.findings is not None
        assert len(kit._last_context.findings) == 2

    async def test_a_function_that_ignores_the_flag_is_refused(self) -> None:
        kit = _kit(httpx.Response(200, json={"items": [{"json": {"rendered": True}}]}))
        kit.params(check_first="before")
        with pytest.raises(NodeConfigurationError, match='"checked": true'):
            await kit.run()
        assert len(kit.requests) == 1

    async def test_a_body_you_build_never_checks(self) -> None:
        kit = _kit(httpx.Response(200, json={"ok": True}))
        kit.params(mode="raw", body={"a": 1}, check_first="before")
        await kit.run()
        assert len(kit.requests) == 1
        assert json.loads(kit.requests[0].content) == {"a": 1}


async def test_a_reply_without_findings_reports_none() -> None:
    kit = _kit(httpx.Response(200, json={"items": [{"json": {"ok": True}}]}))
    await kit.run()
    assert kit._last_context is not None
    assert kit._last_context.findings is None


async def test_a_refused_call_is_a_configuration_error() -> None:
    kit = _kit(httpx.Response(403))
    with pytest.raises(NodeConfigurationError, match="refused"):
        await kit.run()


async def test_throttling_is_retryable() -> None:
    kit = _kit(httpx.Response(429))
    with pytest.raises(StepExecutionError, match="rate limiting"):
        await kit.run()


async def test_a_step_without_a_connection_says_so() -> None:
    kit = _kit().credentials({})
    with pytest.raises(NodeConfigurationError, match="choose a connection"):
        await kit.run()


async def test_an_uninstalled_provider_is_named() -> None:
    kit = _kit().params(provider="gcp_cloud_run")
    with pytest.raises(NodeConfigurationError, match="'gcp_cloud_run' provider is not installed"):
        await kit.run()


async def test_a_timeout_past_the_ceiling_is_refused() -> None:
    kit = _kit().params(timeout_s=360)
    with pytest.raises(NodeConfigurationError, match="at most 300 s"):
        await kit.run()
    assert kit.requests == []


async def test_attachments_are_sent_as_links_the_function_can_download() -> None:
    item = Item.model_validate(
        {
            "json": {},
            "binary": {
                "f": {
                    "id": "b1",
                    "mime_type": "text/plain",
                    "size_bytes": 1,
                    "storage_key": "ws/ws_test/binary/b1",
                }
            },
        }
    )
    kit = _kit(httpx.Response(200, json=[])).inputs("main", [item]).params(files_link_minutes=30)
    await kit.run()
    (request,) = kit.requests
    sent = json.loads(request.content)["items"][0]["binary"]["f"]
    # C4: a link, never the bytes or the storage key on its own.
    assert sent["url"] == "https://binaries.test/ws/ws_test/binary/b1?expires=1800"
    assert sent["mime_type"] == "text/plain"
    assert "storage_key" not in sent


async def test_the_files_sent_are_part_of_the_calls_identity() -> None:
    def with_file(binary_id: str) -> Item:
        return Item.model_validate(
            {
                "json": {"same": True},
                "binary": {
                    "f": {
                        "id": binary_id,
                        "mime_type": "video/mp4",
                        "size_bytes": 1,
                        "storage_key": f"ws/ws_test/binary/{binary_id}",
                    }
                },
            }
        )

    keys = []
    for binary_id in ("b1", "b2"):
        kit = _kit(httpx.Response(200, json=[])).inputs("main", [with_file(binary_id)])
        await kit.run()
        keys.append(json.loads(kit.requests[0].content)["idempotency_key"])
    assert keys[0] != keys[1]


async def test_a_link_that_cannot_be_made_names_the_step(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    item = Item.model_validate(
        {
            "json": {},
            "binary": {"f": {"id": "b1", "mime_type": "a/b", "size_bytes": 1, "storage_key": "k"}},
        }
    )
    kit = _kit().inputs("main", [item])
    ctx = kit.context()

    async def refuse(ref: BinaryRef, *, expires_s: int = 900) -> Any:
        raise NodeConfigurationError("this Tamtree keeps files on its own disk")

    monkeypatch.setattr(ctx, "binary_url", refuse)
    with pytest.raises(NodeConfigurationError, match="Cloud Function: this Tamtree keeps files"):
        await CloudFunctionNode().execute(ctx)
    assert kit.requests == []


# -- parse_reply ---------------------------------------------------------------


def test_a_bare_list_is_the_items_and_plain_objects_are_wrapped() -> None:
    items, _, error, _ = parse_reply(b'[{"a": 1}, {"json": {"b": 2}}]', None, mode="envelope")
    assert [item.json_ for item in items] == [{"a": 1}, {"b": 2}]
    assert error is None


def test_an_empty_reply_is_no_items() -> None:
    assert parse_reply(b"", None, mode="envelope") == ([], [], None, None)


def test_a_malformed_finding_is_dropped_with_a_log_line_not_a_failure() -> None:
    body = json.dumps(
        {
            "items": [],
            "findings": [
                {"level": "error", "message": "kept"},
                {"level": "fatal", "message": "not a level"},
                "just a string",
                {"level": "info", "message": "m", "frame": 3},
            ],
        }
    ).encode()
    _, logs, error, findings = parse_reply(body, None, mode="envelope")
    assert error is None
    assert findings == [{"level": "error", "message": "kept"}]
    assert len(logs) == 3
    assert logs[0].startswith("Warning: the reply's findings[1] was dropped: level")
    assert logs[2].startswith("Warning: the reply's findings[3] was dropped: frame")


def test_an_empty_findings_list_is_kept_as_a_measured_nothing() -> None:
    assert parse_reply(b'{"findings": []}', None, mode="envelope")[3] == []


def test_a_non_json_envelope_reply_quotes_its_start() -> None:
    with pytest.raises(StepExecutionError, match=r"not JSON\. It starts: '<html>"):
        parse_reply(b"<html>oops</html>", "text/html", mode="envelope")


def test_raw_mode_reads_whatever_came_back() -> None:
    assert [i.json_ for i in parse_reply(b"42", None, mode="raw")[0]] == [{"result": 42}]
    assert [i.json_ for i in parse_reply(b"plain", None, mode="raw")[0]] == [{"body": "plain"}]
    listed = parse_reply(b'[{"a": 1}, 2]', None, mode="raw")[0]
    assert [i.json_ for i in listed] == [{"a": 1}, {"result": 2}]


# -- AWS Lambda through the node --------------------------------------------------


class _FakeLambda:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    def invoke(self, **kwargs: object) -> dict[str, object]:
        self.calls.append(kwargs)
        return {"StatusCode": 200, "Payload": io.BytesIO(b'[{"done": true}]')}


def _aws_kit(connection: dict[str, dict[str, str]], fake: _FakeLambda) -> NodeTestKit:
    return (
        NodeTestKit(CloudFunctionNode())
        .inputs("main", [Item.model_validate({"json": {"n": 0}})])
        .credentials(connection)
        .function_providers(AwsLambdaProvider(client_factory=lambda creds, r, t, i: fake))
        .params(provider="aws_lambda", function="tamtree-echo", region="eu-west-1")
    )


async def test_an_aws_role_connection_assumes_the_role_with_its_external_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked: list[dict[str, str]] = []

    async def fake_assume(**kwargs: str) -> AwsCredentials:
        asked.append(kwargs)
        return AwsCredentials(access_key_id="ASIA", secret_access_key="s", session_token="t")

    monkeypatch.setattr("tamtree_nodes.functions.aws_identity.assume_role", fake_assume)
    fake = _FakeLambda()
    role = {"role_arn": "arn:aws:iam::1:role/r", "external_id": "tamtree-abc"}
    outputs = await _aws_kit({"aws_role": role}, fake).run()

    assert [item.json_ for item in outputs["main"]] == [{"done": True}]
    ((call,),) = [asked]
    assert call["role_arn"] == "arn:aws:iam::1:role/r"
    assert call["external_id"] == "tamtree-abc"
    assert call["region"] == "eu-west-1"
    assert fake.calls[0]["FunctionName"] == "tamtree-echo"


async def test_an_access_key_connection_signs_with_its_own_keys() -> None:
    fake = _FakeLambda()
    keys = {"aws_access_key_id": "AKIA", "aws_secret_access_key": "s"}
    await _aws_kit({"aws_sigv4": keys}, fake).run()
    assert len(fake.calls) == 1


async def test_access_keys_supply_the_region_when_the_step_names_none() -> None:
    """Access keys carry their region as `aws_region_name`, as Bedrock stores it."""
    regions: list[str] = []

    def factory(creds: AwsCredentials, region: str, timeout: float, invoke: bool) -> _FakeLambda:
        regions.append(region)
        return _FakeLambda()

    keys = {
        "aws_access_key_id": "AKIA",
        "aws_secret_access_key": "s",
        "aws_region_name": "ap-southeast-2",
    }
    kit = _aws_kit({"aws_sigv4": keys}, _FakeLambda())
    kit.function_providers(AwsLambdaProvider(client_factory=factory)).params(region="")
    await kit.run()
    assert regions == ["ap-southeast-2"]


async def test_a_role_tamtree_cannot_assume_is_a_configuration_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def refused(**kwargs: str) -> AwsCredentials:
        raise FunctionTrustError("could not assume", missing="sts:ExternalId = tamtree-abc")

    monkeypatch.setattr("tamtree_nodes.functions.aws_identity.assume_role", refused)
    role = {"role_arn": "arn:aws:iam::1:role/r", "external_id": "tamtree-abc"}
    with pytest.raises(NodeConfigurationError, match="could not assume"):
        await _aws_kit({"aws_role": role}, _FakeLambda()).run()


async def test_a_missing_region_is_a_configuration_error() -> None:
    keys = {"aws_access_key_id": "AKIA", "aws_secret_access_key": "s"}
    kit = _aws_kit({"aws_sigv4": keys}, _FakeLambda()).params(region="")
    with pytest.raises(NodeConfigurationError, match="region"):
        await kit.run()


# -- F2.5: long jobs suspend the step ------------------------------------------------


async def test_a_callback_step_sends_its_resume_url_and_suspends() -> None:
    from datetime import UTC, datetime

    from tamtree_plugin_sdk import CallbackWait, ResumeEvent

    kit = _kit(httpx.Response(202)).params(wait_for="callback", max_wait_s=600)
    suspended = await kit.run_until_suspended()

    assert isinstance(suspended.how, CallbackWait)
    [handle] = kit.resume_handles
    envelope = json.loads(kit.requests[0].content)
    assert envelope["callback"]["url"] == handle.url
    assert suspended.state == {
        "provider": "https",
        "mode": "envelope",
        "function": "",
        "region": None,
    }

    body = json.dumps({"items": [{"json": {"done": True}}], "logs": ["finished"]}).encode()
    outputs = await kit.state(suspended.state).resume(
        ResumeEvent(body=body, content_type="application/json", received_at=datetime.now(UTC))
    )
    assert [item.json_ for item in outputs["main"]] == [{"done": True}]


async def test_a_callback_step_asks_for_signatures_from_its_signed_connection() -> None:
    kit = _kit(httpx.Response(202)).params(wait_for="callback")
    await kit.run_until_suspended()
    assert kit._last_context is not None
    assert kit._last_context.signing_connections == ["https_function"]

    unsigned = (
        _kit(httpx.Response(202))
        .credentials({"https_function": {"url": "https://fn.example.com/run"}})
        .params(wait_for="callback")
    )
    await unsigned.run_until_suspended()
    assert unsigned._last_context is not None
    assert unsigned._last_context.signing_connections == [None]


async def test_a_providers_warning_waits_in_the_state_and_shows_on_resume() -> None:
    # Logs reported before a suspend are dropped with the suspended half, so
    # the warning rides the token's state and the resumed half reports it.
    from datetime import UTC, datetime

    from tamtree_plugin_sdk import Accepted, ResumeEvent

    class Advising(HttpsFunctionProvider):
        async def invoke(self, conn, ref, call):  # type: ignore[no-untyped-def]
            await super().invoke(conn, ref, call)
            return Accepted(warnings=["it may run twice"])

    kit = _kit(httpx.Response(202)).function_providers(Advising()).params(wait_for="callback")
    suspended = await kit.run_until_suspended()
    assert suspended.state["warnings"] == ["it may run twice"]

    body = json.dumps({"items": [], "logs": ["finished"]}).encode()
    await kit.state(suspended.state).resume(
        ResumeEvent(body=body, content_type="application/json", received_at=datetime.now(UTC))
    )
    assert kit._last_context is not None
    assert kit._last_context.logs == ["Warning: it may run twice", "finished"]


async def test_a_callback_the_function_reports_as_an_error_fails_the_step() -> None:
    from datetime import UTC, datetime

    from tamtree_plugin_sdk import ResumeEvent

    kit = _kit(httpx.Response(202)).params(wait_for="callback")
    suspended = await kit.run_until_suspended()
    body = json.dumps({"items": [], "error": {"message": "out of memory"}}).encode()
    with pytest.raises(StepExecutionError, match="out of memory"):
        await kit.state(suspended.state).resume(
            ResumeEvent(body=body, content_type="application/json", received_at=datetime.now(UTC))
        )


async def test_a_polling_step_parks_the_status_url_and_polls_it() -> None:
    from tamtree_plugin_sdk import PollWait

    kit = _kit(httpx.Response(202, headers={"location": "/jobs/7", "retry-after": "12"})).params(
        wait_for="polling", max_wait_s=900
    )
    suspended = await kit.run_until_suspended()
    assert isinstance(suspended.how, PollWait)
    assert suspended.how.first_after_s == 12
    assert suspended.how.max_wait_s == 900
    assert suspended.state["handle"]["status_url"] == "https://fn.example.com/jobs/7"

    pending = await kit.state(suspended.state).responses([httpx.Response(202)]).poll()
    assert not pending.done

    done = await kit.responses(
        [httpx.Response(200, json={"items": [{"json": {"rows": 40}}]})]
    ).poll()
    assert done.done and done.output is not None
    assert [item.json_ for item in done.output["main"]] == [{"rows": 40}]
    assert str(kit.requests[-1].url) == "https://fn.example.com/jobs/7"


async def test_a_long_job_is_one_call_with_all_items() -> None:
    kit = _kit(httpx.Response(202), items=2).params(wait_for="callback", batch="per_item")
    with pytest.raises(NodeConfigurationError, match="one call with all its items"):
        await kit.run()
    assert kit.requests == []


async def test_a_raw_body_cannot_carry_a_callback_url() -> None:
    kit = _kit(httpx.Response(202)).params(wait_for="callback", mode="raw", body={})
    with pytest.raises(NodeConfigurationError, match="Until a webhook is called"):
        await kit.run()


def test_the_manifest_refuses_both_combinations_at_save() -> None:
    whens = [constraint.when for constraint in CloudFunctionNode.manifest.constraints]
    assert {"batch": ["per_item"], "wait_for": ["callback", "polling"]} in whens
    assert {"mode": ["raw"], "wait_for": ["callback"]} in whens


# -- C3: a reply's files become attachments (ADR 0010) --------------------------

_SOURCE_KEY = "test-binary-source-key"
_MP4 = {
    "url": "https://renders.s3.amazonaws.com/jobs/1/out.mp4?X-Amz-Signature=abc",
    "file_name": "out.mp4",
    "size_bytes": 4200000,
    "expires_at": "2026-10-19T12:00:00Z",
}


def _reply_with(binary: dict[str, object]) -> httpx.Response:
    return httpx.Response(200, json={"items": [{"json": {"title": "Fine"}, "binary": binary}]})


async def test_a_reply_file_becomes_a_signed_link_attachment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tamtree_plugin_sdk import UrlSource, source_signature_valid

    monkeypatch.setenv("TAMTREE_BINARY_SOURCE_KEY", _SOURCE_KEY)
    kit = _kit(_reply_with({"mp4": _MP4}))
    ctx = kit.context()
    outputs = await CloudFunctionNode().execute(ctx)

    (item,) = outputs["main"]
    ref = (item.binary or {})["mp4"]
    assert isinstance(ref.source, UrlSource)
    assert ref.source.url == _MP4["url"]
    assert ref.mime_type == "video/mp4"  # from the file name
    assert ref.size_bytes == 4200000
    assert ref.storage_key == f"ws/{ctx.workspace_id}/runs/{ctx.run_id}/binary/{ref.id}"
    assert source_signature_valid(key=_SOURCE_KEY.encode(), workspace_id=ctx.workspace_id, ref=ref)
    # O6: the link stays on the JSON for one minor version.
    assert item.json_["_files"] == {"mp4": _MP4["url"]}
    assert ctx._binaries == {}  # nothing fetched: no step has read it


async def test_an_s3_location_with_a_files_connection_is_an_s3_attachment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tamtree_plugin_sdk import S3Source

    monkeypatch.setenv("TAMTREE_BINARY_SOURCE_KEY", _SOURCE_KEY)
    s3 = {"bucket": "renders", "key": "jobs/1/out.mp4", "region": "ap-southeast-2"}
    with_connection = await (
        _kit(_reply_with({"mp4": {**_MP4, "s3": s3}})).params(files_connection="cred-9").run()
    )
    ref = (with_connection["main"][0].binary or {})["mp4"]
    assert ref.source == S3Source(
        kind="s3",
        bucket="renders",
        key="jobs/1/out.mp4",
        region="ap-southeast-2",
        credential_id="cred-9",
    )

    without = await _kit(_reply_with({"mp4": {**_MP4, "s3": s3}})).run()
    assert (without["main"][0].binary or {})["mp4"].source.kind == "url"  # type: ignore[union-attr]


async def test_without_a_source_key_reply_files_stay_links(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("TAMTREE_BINARY_SOURCE_KEY", raising=False)
    outputs = await _kit(_reply_with({"mp4": _MP4})).run()
    (item,) = outputs["main"]
    assert item.binary is None
    assert item.json_["_files"] == {"mp4": _MP4["url"]}


async def test_fetch_right_away_reads_every_reply_file_before_the_step_ends(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TAMTREE_BINARY_SOURCE_KEY", _SOURCE_KEY)
    kit = _kit(_reply_with({"mp4": _MP4, "srt": {**_MP4, "file_name": "out.srt"}}))
    kit.params(fetch_files="right_away")
    ctx = kit.context()
    read: list[str] = []

    async def get_binary(ref: BinaryRef) -> bytes:
        read.append(ref.file_name or "")
        return b""

    monkeypatch.setattr(ctx, "get_binary", get_binary)
    await CloudFunctionNode().execute(ctx)
    assert sorted(read) == ["out.mp4", "out.srt"]
