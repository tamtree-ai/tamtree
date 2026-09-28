"""§17.13 how an AWS connection becomes keys, and how a role is tested: in
with this connection's External ID, and *refused* without one."""

from typing import Any

import pytest
from tamtree_nodes.functions import aws_identity
from tamtree_plugin_sdk import AwsCredentials, FunctionTrustError, IdentityUnavailable

KEYS = AwsCredentials(access_key_id="ASIA", secret_access_key="s", session_token="t")
ROLE = "arn:aws:iam::123456789012:role/tamtree-functions"


def _patch(
    monkeypatch: pytest.MonkeyPatch, *, with_id: Exception | None, without_id: Exception | None
) -> None:
    def assume(role_arn: str, external_id: str, region: str, session_name: str) -> AwsCredentials:
        if with_id is not None:
            raise with_id
        return KEYS

    def assume_without(role_arn: str, region: str) -> None:
        if without_id is not None:
            raise without_id

    monkeypatch.setattr(aws_identity, "_assume", assume)
    monkeypatch.setattr(aws_identity, "_assume_without_external_id", assume_without)


async def test_a_role_that_requires_the_external_id_passes(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch(
        monkeypatch,
        with_id=None,
        without_id=FunctionTrustError("refused", missing="sts:ExternalId"),
    )
    ok, message = await aws_identity.probe_role(role_arn=ROLE, external_id="x", region="us-east-1")
    assert ok, message
    assert "requires" in message


async def test_a_role_that_trusts_tamtree_without_an_external_id_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Any Tamtree workspace that learned the ARN could use this role."""
    _patch(monkeypatch, with_id=None, without_id=None)
    ok, message = await aws_identity.probe_role(role_arn=ROLE, external_id="x", region="us-east-1")
    assert not ok
    assert "without an External ID" in message
    assert "sts:ExternalId" in message


async def test_a_role_that_refuses_tamtree_names_the_trust_condition(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    refused = FunctionTrustError("could not assume", missing="sts:ExternalId = tamtree-abc")
    _patch(monkeypatch, with_id=refused, without_id=None)
    ok, message = await aws_identity.probe_role(role_arn=ROLE, external_id="x", region="us-east-1")
    assert not ok
    assert "sts:ExternalId = tamtree-abc" in message


@pytest.mark.parametrize("region", ["attacker.example/", "x.internal.corp#", "us-east-1.evil"])
async def test_a_region_never_becomes_a_hostname(
    region: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The connection Test passes the free-text default region straight through.
    A hostile one must be refused before any request is signed or sent."""

    def no_client(*_: object, **__: object) -> None:
        raise AssertionError("an STS client was built for a region that is not one")

    monkeypatch.setattr("boto3.client", no_client)
    ok, message = await aws_identity.probe_role(role_arn=ROLE, external_id="x", region=region)
    assert not ok and "is not an AWS region" in message


async def test_access_keys_are_tested_by_asking_aws_whose_they_are(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[tuple[str, str]] = []

    def caller(keys: AwsCredentials, region: str) -> str:
        seen.append((keys.access_key_id, region))
        return "arn:aws:iam::123456789012:user/tamtree-local"

    monkeypatch.setattr(aws_identity, "_caller_arn", caller)
    fields = {"aws_access_key_id": "AKIA", "aws_secret_access_key": "s"}
    ok, message = await aws_identity.probe_keys(fields, region="ap-southeast-2")
    assert ok and message == "connected as arn:aws:iam::123456789012:user/tamtree-local"
    assert seen == [("AKIA", "ap-southeast-2")]


async def test_incomplete_or_badly_placed_keys_are_refused_before_any_call(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def no_client(*_: object, **__: object) -> None:
        raise AssertionError("an STS client was built")

    monkeypatch.setattr("boto3.client", no_client)
    ok, message = await aws_identity.probe_keys({"aws_access_key_id": "AKIA"}, region="us-east-1")
    assert not ok and "no access keys" in message
    fields = {"aws_access_key_id": "AKIA", "aws_secret_access_key": "s"}
    ok, message = await aws_identity.probe_keys(fields, region="attacker.example/")
    assert not ok and "is not an AWS region" in message


async def test_a_connection_saved_before_its_role_exists_says_what_to_do() -> None:
    ok, message = await aws_identity.probe_role(role_arn="", external_id="x", region="us-east-1")
    assert not ok and "no role ARN yet" in message


async def test_access_keys_are_used_as_stored() -> None:
    fields = {"aws_access_key_id": "AKIA", "aws_secret_access_key": "s"}
    keys = await aws_identity.aws_credentials_for(
        "aws_sigv4", fields, region="us-east-1", session_name="t"
    )
    assert keys.access_key_id == "AKIA" and keys.session_token is None


@pytest.mark.parametrize(
    ("kind", "fields"),
    [
        ("aws_role", {"role_arn": ROLE}),
        ("aws_role", {"external_id": "x"}),
        ("aws_sigv4", {"aws_access_key_id": "AKIA"}),
        ("x", {}),
    ],
)
async def test_an_incomplete_connection_has_no_identity(kind: str, fields: dict[str, str]) -> None:
    with pytest.raises(IdentityUnavailable):
        await aws_identity.aws_credentials_for(kind, fields, region="us-east-1", session_name="t")


async def test_a_role_is_assumed_once_then_cached(monkeypatch: pytest.MonkeyPatch) -> None:
    aws_identity.clear_cache()
    calls: list[str] = []

    def assume(role_arn: str, external_id: str, region: str, session_name: str) -> AwsCredentials:
        calls.append(region)
        return KEYS

    monkeypatch.setattr(aws_identity, "_assume", assume)
    for _ in range(3):
        await aws_identity.assume_role(
            role_arn=ROLE, external_id="x", region="us-east-1", session_name="s"
        )
    await aws_identity.assume_role(
        role_arn=ROLE, external_id="x", region="eu-west-1", session_name="s"
    )
    assert calls == ["us-east-1", "eu-west-1"]
    aws_identity.clear_cache()


async def test_the_principal_is_reported_as_the_role_not_the_session(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeSts:
        def get_caller_identity(self) -> dict[str, Any]:
            return {"Arn": "arn:aws:sts::123456789012:assumed-role/tamtree-worker/i-0abc"}

    monkeypatch.setattr(
        "tamtree_nodes.functions.aws_identity.boto3.client", lambda service, **kw: FakeSts()
    )
    assert await aws_identity.caller_principal_arn() == (
        "arn:aws:iam::123456789012:role/tamtree-worker"
    )
