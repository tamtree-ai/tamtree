"""§17.13 Standard Webhooks — the signature a function verifies with an
off-the-shelf library, so it must be the spec's, byte for byte."""

import httpx
import pytest
from pydantic import ValidationError
from tamtree_plugin_sdk import ParamField, request_bounded
from tamtree_plugin_sdk.standard_webhooks import (
    SECRET_PREFIX,
    WebhookVerificationError,
    generate_secret,
    sign,
    signed_headers,
    verify,
)

# The published test vector every Standard Webhooks library checks against.
SECRET = "whsec_MfKQ9r8GKYqrTwjUPD8ILPZIo2LaLaSw"
MSG_ID = "msg_p5jXN8AQM9LWM0D4loKWxJek"
TIMESTAMP = 1614265330
BODY = b'{"test": 2432232314}'
EXPECTED = "v1,g0hM9SsE+OTPJTGt/tmIKtSyZlE3uFJELVlNIOLJ1OE="


def test_signs_the_published_test_vector() -> None:
    assert sign(SECRET, msg_id=MSG_ID, timestamp=TIMESTAMP, body=BODY) == EXPECTED


def test_verifies_its_own_headers() -> None:
    headers = signed_headers(SECRET, msg_id=MSG_ID, body=BODY, timestamp=TIMESTAMP)
    assert verify(SECRET, headers, BODY, now=TIMESTAMP + 10) == MSG_ID


def test_header_names_are_case_insensitive() -> None:
    headers = {
        "Webhook-Id": MSG_ID,
        "Webhook-Timestamp": str(TIMESTAMP),
        "Webhook-Signature": EXPECTED,
    }
    assert verify(SECRET, headers, BODY, now=TIMESTAMP) == MSG_ID


def test_any_one_matching_entry_is_enough() -> None:
    """What makes secret rotation seamless: old and new signatures side by side."""
    headers = signed_headers(SECRET, msg_id=MSG_ID, body=BODY, timestamp=TIMESTAMP)
    headers["webhook-signature"] = "v1,bm90LWl0 " + headers["webhook-signature"]
    assert verify(SECRET, headers, BODY, now=TIMESTAMP) == MSG_ID


@pytest.mark.parametrize(
    ("mutate", "reason"),
    [
        (lambda h, b: (h, b + b" "), "no webhook-signature entry matches"),
        (lambda h, b: ({**h, "webhook-id": "msg_other"}, b), "no webhook-signature entry"),
        (lambda h, b: ({k: v for k, v in h.items() if k != "webhook-id"}, b), "missing"),
        (lambda h, b: ({**h, "webhook-timestamp": "soon"}, b), "not a unix time"),
    ],
)
def test_a_tampered_request_is_refused(mutate: object, reason: str) -> None:
    headers = signed_headers(SECRET, msg_id=MSG_ID, body=BODY, timestamp=TIMESTAMP)
    bad_headers, bad_body = mutate(headers, BODY)  # type: ignore[operator]
    with pytest.raises(WebhookVerificationError, match=reason):
        verify(SECRET, bad_headers, bad_body, now=TIMESTAMP)


def test_an_old_request_is_refused_as_a_replay() -> None:
    headers = signed_headers(SECRET, msg_id=MSG_ID, body=BODY, timestamp=TIMESTAMP)
    with pytest.raises(WebhookVerificationError, match="tolerance"):
        verify(SECRET, headers, BODY, now=TIMESTAMP + 301)


def test_a_generated_secret_round_trips() -> None:
    secret = generate_secret()
    assert secret.startswith(SECRET_PREFIX)
    headers = signed_headers(secret, msg_id="m1", body=b"{}", timestamp=TIMESTAMP)
    assert verify(secret, headers, b"{}", now=TIMESTAMP) == "m1"


# -- request_bounded -----------------------------------------------------------


async def test_request_bounded_can_refuse_to_follow_a_redirect() -> None:
    """A caller carrying one origin's credential opts out of redirects rather
    than re-send it to wherever the far side points."""
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        if request.url.host == "fn.test":
            return httpx.Response(307, headers={"location": "https://elsewhere.test/"})
        return httpx.Response(200)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        response = await request_bounded(
            client, "POST", "https://fn.test/run", max_bytes=1024, follow_redirects=False
        )
    assert response.status_code == 307
    assert seen == ["https://fn.test/run"]


# -- ParamField.max_value ------------------------------------------------------


def test_max_value_bounds_numbers_only() -> None:
    assert ParamField(name="t", label="T", type="number", max_value=300).max_value == 300
    with pytest.raises(ValidationError, match="max_value"):
        ParamField(name="t", label="T", type="string", max_value=300)
