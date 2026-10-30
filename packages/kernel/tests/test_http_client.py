"""SSRF and egress-allowlist fixtures for SafeHttpClient (SEC-C1/C2)."""

import asyncio
import ipaddress
import socket
from typing import Any

import httpx
import pytest
from tamtree_kernel.errors import ErrorCategory, classify
from tamtree_plugin_sdk.http_client import (
    AUTH_REQUEST,
    AUTH_REQUEST_EXTENSION,
    DEFAULT_MAX_RESPONSE_BYTES,
    DryRunSendError,
    EgressPolicyError,
    ResponseTooLargeError,
    SafeHttpClient,
    check_egress_host,
    credential_auth_headers,
    get_bounded,
)


@pytest.mark.asyncio
async def test_rejects_non_http_schemes() -> None:
    client = SafeHttpClient(block_private=True)
    with pytest.raises(EgressPolicyError, match="scheme"):
        await client.request("GET", "ftp://example.com/")


@pytest.mark.asyncio
async def test_rejects_loopback_when_private_blocked() -> None:
    client = SafeHttpClient(block_private=True)
    with pytest.raises(EgressPolicyError, match="blocked"):
        await client.request("GET", "http://127.0.0.1/")


@pytest.mark.asyncio
async def test_allows_loopback_when_private_allowed() -> None:
    client = SafeHttpClient(block_private=False, timeout=0.5)
    try:
        await client.request("GET", "http://127.0.0.1:1/")
    except EgressPolicyError:
        pytest.fail("loopback should be allowed when block_private=false")
    except (OSError, httpx.ConnectError):
        pass


@pytest.mark.asyncio
async def test_rejects_rfc1918_literal() -> None:
    client = SafeHttpClient(block_private=True)
    with pytest.raises(EgressPolicyError, match="blocked"):
        await client.request("GET", "http://10.0.0.1/")


@pytest.mark.asyncio
async def test_rejects_private_resolved_host(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_resolve(host: str, port: int) -> list[tuple[int, str]]:
        return [(2, "10.0.0.5")]  # AF_INET

    monkeypatch.setattr("tamtree_plugin_sdk.http_client._resolve_host", fake_resolve)
    client = SafeHttpClient(block_private=True)
    with pytest.raises(EgressPolicyError, match="blocked"):
        await client.request("GET", "http://public.example/")


def _patch_getaddrinfo_gaierror(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make the running loop's DNS resolution fail the way a genuinely
    unresolvable host does — raising `gaierror`, not returning an empty list."""
    loop = asyncio.get_running_loop()

    async def boom(*args: object, **kwargs: object) -> object:
        raise socket.gaierror(socket.EAI_NONAME, "nodename nor servname provided")

    monkeypatch.setattr(loop, "getaddrinfo", boom)


@pytest.mark.asyncio
async def test_request_dns_failure_becomes_egress_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A host that does not resolve must surface as `EgressPolicyError`, not a
    raw `socket.gaierror` — otherwise the poll fail-soft handler (which catches
    ValueError, not OSError) lets the activity crash instead of sanitizing it."""
    _patch_getaddrinfo_gaierror(monkeypatch)
    client = SafeHttpClient(block_private=True)
    with pytest.raises(EgressPolicyError, match="resolve"):
        await client.request("GET", "https://does-not-exist.invalid/")


@pytest.mark.asyncio
async def test_check_egress_host_dns_failure_becomes_egress_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Same conversion on the connector path (S3/Postgres go through
    `check_egress_host`, never `ctx.http()`)."""
    _patch_getaddrinfo_gaierror(monkeypatch)
    with pytest.raises(EgressPolicyError, match="resolve"):
        await check_egress_host("does-not-exist.invalid", 443, block_private=False)


@pytest.mark.asyncio
async def test_egress_allowlist_suffix_match() -> None:
    client = SafeHttpClient(block_private=False, egress_allowlist=["api.example.com"])
    with pytest.raises(EgressPolicyError, match="allowlist"):
        await client.request("GET", "http://evil.example/")


@pytest.mark.asyncio
async def test_egress_allowlist_allows_subdomain(monkeypatch: pytest.MonkeyPatch) -> None:
    """A subdomain of an allowlisted host passes the egress allowlist and
    proceeds to connect — which then fails on the closed port, not on policy."""

    async def fake_resolve(host: str, port: int) -> list[tuple[int, str]]:
        assert host == "v1.api.example.com"
        return [(2, "93.184.216.34")]

    monkeypatch.setattr("tamtree_plugin_sdk.http_client._resolve_host", fake_resolve)
    client = SafeHttpClient(block_private=False, egress_allowlist=["api.example.com"], timeout=0.5)
    try:
        await client.request("GET", "http://v1.api.example.com:1/")
    except EgressPolicyError:
        pytest.fail("allowlisted subdomain should pass egress policy")
    except (OSError, httpx.HTTPError):
        pass


@pytest.mark.asyncio
async def test_check_egress_host_rejects_private() -> None:
    with pytest.raises(EgressPolicyError, match="blocked"):
        await check_egress_host("127.0.0.1", 5432, block_private=True)


@pytest.mark.asyncio
async def test_check_egress_host_allows_public() -> None:
    await check_egress_host("8.8.8.8", 443, block_private=True)  # no raise


@pytest.mark.asyncio
async def test_check_egress_host_override_honored() -> None:
    await check_egress_host("127.0.0.1", 5432, block_private=False)  # no raise


@pytest.mark.asyncio
async def test_check_egress_host_enforces_allowlist() -> None:
    with pytest.raises(EgressPolicyError, match="allowlist"):
        await check_egress_host(
            "evil.example", block_private=False, egress_allowlist=["api.example.com"]
        )


@pytest.mark.asyncio
async def test_check_egress_host_rejects_metadata_literal() -> None:
    with pytest.raises(EgressPolicyError, match="blocked"):
        await check_egress_host("169.254.169.254", 80, block_private=True)


@pytest.mark.asyncio
async def test_check_egress_host_rejects_empty() -> None:
    with pytest.raises(EgressPolicyError, match="empty"):
        await check_egress_host("", 443, block_private=True)


@pytest.mark.asyncio
async def test_pinned_request_sets_sni_to_hostname(monkeypatch: pytest.MonkeyPatch) -> None:
    """The dial target is pinned to the resolved IP, but TLS SNI / cert
    verification must use the real hostname — else SNI-strict HTTPS servers
    abort with a handshake failure (regression for pinning-vs-SNI)."""

    async def fake_resolve(host: str, port: int) -> list[tuple[int, str]]:
        return [(2, "93.184.216.34")]  # AF_INET

    monkeypatch.setattr("tamtree_plugin_sdk.http_client._resolve_host", fake_resolve)
    client = SafeHttpClient(block_private=False)
    request = await client._pin_request("GET", httpx.URL("https://example.com/path"))

    assert request.url.host == "93.184.216.34"  # TCP dial stays on the pinned IP
    assert request.extensions.get("sni_hostname") == "example.com"
    assert request.headers["Host"] == "example.com"


@pytest.mark.asyncio
async def test_pinned_request_preserves_caller_extensions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_resolve(host: str, port: int) -> list[tuple[int, str]]:
        return [(2, "93.184.216.34")]

    monkeypatch.setattr("tamtree_plugin_sdk.http_client._resolve_host", fake_resolve)
    client = SafeHttpClient(block_private=False)
    request = await client._pin_request(
        "GET", httpx.URL("https://example.com/"), extensions={"timeout": {"connect": 1.0}}
    )

    assert request.extensions.get("sni_hostname") == "example.com"
    assert request.extensions.get("timeout") == {"connect": 1.0}


@pytest.mark.asyncio
async def test_rejects_oversized_response(monkeypatch: pytest.MonkeyPatch) -> None:
    """The streamed response-size cap that governs binary downloads (P14 HTTP
    node `response_format=binary`): the body is aborted the moment it exceeds
    `max_response_bytes`, so an oversized fetch never buffers whole."""

    async def fake_resolve(host: str, port: int) -> list[tuple[int, str]]:
        return [(2, "93.184.216.34")]

    monkeypatch.setattr("tamtree_plugin_sdk.http_client._resolve_host", fake_resolve)
    client = SafeHttpClient(block_private=False, max_response_bytes=8)
    client._client = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, content=b"x" * 64)),
        follow_redirects=False,
    )
    with pytest.raises(ResponseTooLargeError):
        await client.request("GET", "http://public.example/big")


# -- how a refusal is reported ----------------------------------------------


@pytest.mark.asyncio
async def test_a_refused_request_is_blamed_on_the_workflow_end_to_end() -> None:
    """The pin that matters: not what this module raises, but what the tenant is
    told once the boundary classifies it.

    Every refusal here is the author's own URL failing our policy. Left
    unclassified they read as `platform.unexpected` — "an internal error, not
    caused by your workflow" — with the sentence naming the host stripped out
    and replaced by a support ref, which is precisely backwards.
    """
    refusals = [
        SafeHttpClient(block_private=True).request("GET", "ftp://example.com/"),
        SafeHttpClient(block_private=True).request("GET", "http://127.0.0.1/"),
        SafeHttpClient(egress_allowlist=["api.allowed.example"]).request(
            "GET", "https://fal.run/model"
        ),
    ]
    for refusal in refusals:
        with pytest.raises(EgressPolicyError) as raised:
            await refusal
        error = classify(raised.value)
        assert error.category is ErrorCategory.WORKFLOW
        assert error.code == "workflow.egress_blocked"
        assert error.message == str(raised.value)


@pytest.mark.asyncio
async def test_an_unreachable_host_is_still_ours_and_still_retryable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The other half of the same rule. A host that does not resolve is *not* a
    policy refusal even though it arrives as one — the `gaierror` cause survives
    the conversion and keeps it `transient`, so a DNS blip is retried rather
    than reported to the author as their mistake."""
    _patch_getaddrinfo_gaierror(monkeypatch)
    with pytest.raises(EgressPolicyError) as raised:
        await SafeHttpClient(block_private=True).request("GET", "https://vendor.invalid/x")
    error = classify(raised.value)
    assert error.code == "transient.network"
    assert error.retryable is True


def test_ip_blocked_covers_cgnat_and_ula() -> None:
    from tamtree_plugin_sdk.http_client import _ip_blocked

    assert _ip_blocked(ipaddress.ip_address("100.64.0.1"), block_private=True)
    assert _ip_blocked(ipaddress.ip_address("fd00::1"), block_private=True)
    assert not _ip_blocked(ipaddress.ip_address("8.8.8.8"), block_private=True)


# --- credential_auth_headers: auth_kind vs type name -------------------------
# A credential type's *name* and its `auth_kind` are different vocabularies.
# Dispatching on the name leaves every named type (`github_api`, `google_api`,
# a contributed `linkedin_api`) matching no branch and calling out with no
# Authorization header at all — while the UI happily shows it as connected.


def test_named_oauth_type_authenticates_on_auth_kind() -> None:
    assert credential_auth_headers("linkedin_api", {"access_token": "tok"}, auth_kind="oauth2") == {
        "Authorization": "Bearer tok"
    }


def test_named_oauth_type_without_auth_kind_sends_nothing() -> None:
    # Pins the regression this parameter exists to close: absent `auth_kind`,
    # a named OAuth type falls through every branch.
    assert credential_auth_headers("linkedin_api", {"access_token": "tok"}) == {}


def test_named_bearer_types_authenticate_on_auth_kind() -> None:
    # `github_api`/`slack_api`/`notion_api`/`telegram_bot` all ship built-in
    # with auth_kind="bearer" and a `token` field.
    for type_ in ("github_api", "slack_api", "notion_api", "telegram_bot"):
        assert credential_auth_headers(type_, {"token": "t"}, auth_kind="bearer") == {
            "Authorization": "Bearer t"
        }, type_


def test_literal_callers_are_unchanged() -> None:
    # Every existing call site passes a literal built-in name and no auth_kind.
    assert credential_auth_headers("bearer", {"token": "b"}) == {"Authorization": "Bearer b"}
    assert credential_auth_headers("api_key", {"api_key": "k"}) == {"Authorization": "k"}
    assert credential_auth_headers("oauth2", {"access_token": "a"}) == {"Authorization": "Bearer a"}
    assert credential_auth_headers("basic_auth", {"username": "u", "password": "p"}) == {
        "Authorization": "Basic dTpw"
    }


def test_basic_auth_kind_matches_the_basic_auth_type_name() -> None:
    # The one place the two vocabularies disagree: type `basic_auth`, kind `basic`.
    by_name = credential_auth_headers("basic_auth", {"username": "u", "password": "p"})
    by_kind = credential_auth_headers(
        "postgres", {"username": "u", "password": "p"}, auth_kind="basic"
    )
    assert by_name == by_kind == {"Authorization": "Basic dTpw"}


def test_api_key_kind_without_an_api_key_field_sends_nothing() -> None:
    # `aws_s3`/`aws_sigv4` are auth_kind="api_key" but carry no `api_key` field
    # (they sign elsewhere). Emitting `Authorization: ""` would be worse than
    # emitting nothing, so the branch is guarded.
    assert credential_auth_headers("aws_s3", {"access_key_id": "a"}, auth_kind="api_key") == {}


def test_unconnected_oauth_credential_sends_nothing() -> None:
    assert credential_auth_headers("google_api", {}, auth_kind="oauth2") == {}
    assert credential_auth_headers("google_api", {"access_token": "  "}, auth_kind="oauth2") == {}


def test_unknown_kind_sends_nothing() -> None:
    assert credential_auth_headers("mystery", {"token": "t"}) == {}


# -- the per-call size cap (`get_bounded`, CONTRACTS_VERSION 1.34.0) ---------
#
# A client is built once per node context with one `max_response_bytes`, and
# the constructor is the only place that value can be set. These cover the
# seam that lets one call ask for more without any node ever reaching around
# this class — and, more importantly, cover that raising the cap raises
# *nothing else*.


def _public_resolver(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_resolve(host: str, port: int) -> list[tuple[int, str]]:
        return [(2, "93.184.216.34")]

    monkeypatch.setattr("tamtree_plugin_sdk.http_client._resolve_host", fake_resolve)


def _serving(client: SafeHttpClient, response: httpx.Response) -> SafeHttpClient:
    client._client = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: response),
        follow_redirects=False,
    )
    return client


@pytest.mark.asyncio
async def test_a_per_call_cap_can_exceed_the_client_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The whole point: a node fetching one large artifact from an expiring
    URL should not have to raise the cap for every request it ever makes."""
    _public_resolver(monkeypatch)
    client = _serving(
        SafeHttpClient(block_private=False, max_response_bytes=8),
        httpx.Response(200, content=b"x" * 64),
    )

    response = await get_bounded(client, "http://public.example/big", max_bytes=128)

    assert response.content == b"x" * 64


@pytest.mark.asyncio
async def test_the_per_call_cap_still_refuses_above_itself(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _public_resolver(monkeypatch)
    client = _serving(
        SafeHttpClient(block_private=False, max_response_bytes=1024),
        httpx.Response(200, content=b"x" * 64),
    )

    with pytest.raises(ResponseTooLargeError):
        await get_bounded(client, "http://public.example/big", max_bytes=32)


@pytest.mark.asyncio
async def test_a_per_call_cap_can_also_lower_the_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """It is an override, not an escape hatch — a caller that knows a response
    should be small can say so."""
    _public_resolver(monkeypatch)
    client = _serving(
        SafeHttpClient(block_private=False, max_response_bytes=DEFAULT_MAX_RESPONSE_BYTES),
        httpx.Response(200, content=b"x" * 64),
    )

    with pytest.raises(ResponseTooLargeError):
        await client.request("GET", "http://public.example/big", max_response_bytes=8)


@pytest.mark.asyncio
async def test_omitting_the_override_leaves_the_client_default_in_force(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Every call written before 1.34.0 behaves exactly as it did."""
    _public_resolver(monkeypatch)
    client = _serving(
        SafeHttpClient(block_private=False, max_response_bytes=8),
        httpx.Response(200, content=b"x" * 64),
    )

    with pytest.raises(ResponseTooLargeError):
        await client.request("GET", "http://public.example/big")


@pytest.mark.asyncio
async def test_raising_the_cap_does_not_relax_the_scheme_allowlist() -> None:
    client = SafeHttpClient(block_private=True)

    with pytest.raises(EgressPolicyError, match="scheme"):
        await get_bounded(client, "ftp://example.com/big", max_bytes=1024)


@pytest.mark.asyncio
async def test_raising_the_cap_does_not_relax_private_range_denial() -> None:
    """The check that matters most: a large-download seam that skipped SSRF
    policy would be the hole SEC-C1 exists to close, reopened by the back
    door."""
    client = SafeHttpClient(block_private=True)

    with pytest.raises(EgressPolicyError, match="blocked"):
        await get_bounded(client, "http://169.254.169.254/latest/meta-data/", max_bytes=1024)

    with pytest.raises(EgressPolicyError, match="blocked"):
        await get_bounded(client, "http://10.0.0.1/big", max_bytes=1024)


@pytest.mark.asyncio
async def test_raising_the_cap_does_not_relax_the_egress_allowlist(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _public_resolver(monkeypatch)
    client = SafeHttpClient(block_private=False, egress_allowlist=["allowed.example"])

    with pytest.raises(EgressPolicyError, match="allowlist"):
        await get_bounded(client, "http://other.example/big", max_bytes=1024)


@pytest.mark.asyncio
async def test_a_redirect_is_still_revalidated_under_a_raised_cap(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Per-hop re-validation is the control an attacker-supplied download URL
    is most likely to probe: a public host that 302s to the metadata service.
    Raising the size cap must not buy a free hop."""

    async def fake_resolve(host: str, port: int) -> list[tuple[int, str]]:
        if host == "public.example":
            return [(2, "93.184.216.34")]
        return [(2, "169.254.169.254")]

    monkeypatch.setattr("tamtree_plugin_sdk.http_client._resolve_host", fake_resolve)
    client = _serving(
        SafeHttpClient(block_private=True),
        httpx.Response(302, headers={"location": "http://metadata.example/latest/"}),
    )

    with pytest.raises(EgressPolicyError, match="blocked"):
        await get_bounded(client, "http://public.example/big", max_bytes=64 * 1024 * 1024)


@pytest.mark.asyncio
async def test_headers_still_reach_the_request_under_a_raised_cap(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _public_resolver(monkeypatch)
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=b"ok")

    client = SafeHttpClient(block_private=False)
    client._client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler), follow_redirects=False
    )

    await get_bounded(client, "http://public.example/big", max_bytes=1024, headers={"X-Probe": "1"})

    assert seen[0].headers["x-probe"] == "1"
    assert seen[0].headers["host"] == "public.example"


@pytest.mark.asyncio
async def test_get_bounded_works_on_a_plain_client_and_still_bounds_it() -> None:
    """Node tests are handed a plain `httpx.AsyncClient` over a MockTransport.
    It carries no egress controls — none of them do, which is why the runtime
    hands nodes a `SafeHttpClient` — but the size bound must still hold, or
    the seam would be untestable from a plugin."""
    plain = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, content=b"x" * 64))
    )

    response = await get_bounded(plain, "http://public.example/big", max_bytes=128)
    assert response.content == b"x" * 64
    assert response.status_code == 200

    with pytest.raises(ResponseTooLargeError):
        await get_bounded(plain, "http://public.example/big", max_bytes=32)


@pytest.mark.asyncio
async def test_a_nonsense_cap_is_refused_rather_than_treated_as_unbounded() -> None:
    client = SafeHttpClient(block_private=False)

    for limit in (0, -1):
        with pytest.raises(ValueError, match="must be positive"):
            await get_bounded(client, "http://public.example/big", max_bytes=limit)


# -- M5: PinnedEgressTransport, the same policy for clients a library drives ---


class _Recorder(httpx.AsyncBaseTransport):
    def __init__(self) -> None:
        self.seen: list[httpx.Request] = []

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        self.seen.append(request)
        return httpx.Response(200, request=request)


@pytest.mark.asyncio
async def test_pinned_transport_refuses_a_name_resolving_to_a_private_address(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tamtree_plugin_sdk.http_client import PinnedEgressTransport

    async def fake_resolve(host: str, port: int) -> list[tuple[socket.AddressFamily, str]]:
        return [(socket.AF_INET, "169.254.169.254")]

    monkeypatch.setattr("tamtree_plugin_sdk.http_client._resolve_host", fake_resolve)
    inner = _Recorder()
    async with httpx.AsyncClient(transport=PinnedEgressTransport(inner=inner)) as client:
        with pytest.raises(EgressPolicyError, match="blocked"):
            await client.get("https://mcp.attacker.test/mcp")
    assert inner.seen == []


@pytest.mark.asyncio
async def test_pinned_transport_dials_the_checked_address_under_the_real_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tamtree_plugin_sdk.http_client import PinnedEgressTransport

    async def fake_resolve(host: str, port: int) -> list[tuple[socket.AddressFamily, str]]:
        return [(socket.AF_INET, "93.184.216.34")]

    monkeypatch.setattr("tamtree_plugin_sdk.http_client._resolve_host", fake_resolve)
    inner = _Recorder()
    async with httpx.AsyncClient(transport=PinnedEgressTransport(inner=inner)) as client:
        await client.get("https://mcp.example.test/mcp")
    [request] = inner.seen
    assert request.url.host == "93.184.216.34"
    assert request.headers["host"] == "mcp.example.test"
    assert request.extensions["sni_hostname"] == "mcp.example.test"


@pytest.mark.asyncio
async def test_pinned_transport_allows_private_when_the_deployment_does(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tamtree_plugin_sdk.http_client import PinnedEgressTransport

    inner = _Recorder()
    transport = PinnedEgressTransport(block_private=False, inner=inner)
    async with httpx.AsyncClient(transport=transport) as client:
        await client.get("http://127.0.0.1:8765/mcp")
    assert inner.seen[0].url.host == "127.0.0.1"


# -- send plan D6: the dry-run backstop -------------------------------------------


class _Reached(Exception):
    """The guard let the call through to the pinning step."""


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
async def test_a_dry_run_refuses_a_send(method: str, monkeypatch: pytest.MonkeyPatch) -> None:
    client = SafeHttpClient(dry_run=True)

    async def reached(*_args: object, **_kwargs: object) -> None:
        raise _Reached

    monkeypatch.setattr(client, "_pin_request", reached)
    with pytest.raises(DryRunSendError, match=f"{method} api.example.com"):
        await client.request(method, "https://api.example.com/orders", json={"a": 1})


@pytest.mark.parametrize(
    ("method", "extensions"),
    [("GET", None), ("HEAD", None), ("POST", AUTH_REQUEST)],
)
async def test_a_dry_run_lets_reads_and_marked_credential_calls_through(
    method: str, extensions: dict[str, object] | None, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = SafeHttpClient(dry_run=True)

    async def reached(*_args: object, **_kwargs: object) -> None:
        raise _Reached

    monkeypatch.setattr(client, "_pin_request", reached)
    kwargs: dict[str, Any] = {"extensions": extensions} if extensions else {}
    with pytest.raises(_Reached):
        await client.request(method, "https://oauth2.googleapis.com/token", **kwargs)


async def test_outside_a_dry_run_a_send_is_not_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    client = SafeHttpClient()

    async def reached(*_args: object, **_kwargs: object) -> None:
        raise _Reached

    monkeypatch.setattr(client, "_pin_request", reached)
    with pytest.raises(_Reached):
        await client.request("POST", "https://api.example.com/orders")


async def test_the_marker_is_not_handed_to_the_transport(monkeypatch: pytest.MonkeyPatch) -> None:
    client = SafeHttpClient(dry_run=True, block_private=False)

    async def resolve(_host: str, _port: int) -> list[tuple[socket.AddressFamily, str]]:
        return [(socket.AF_INET, "93.184.216.34")]

    monkeypatch.setattr("tamtree_plugin_sdk.http_client._resolve_host", resolve)
    request = await client._pin_request(
        "POST", httpx.URL("https://oauth2.googleapis.com/token"), extensions=AUTH_REQUEST
    )
    assert AUTH_REQUEST_EXTENSION not in request.extensions
    assert request.extensions["sni_hostname"] == "oauth2.googleapis.com"
