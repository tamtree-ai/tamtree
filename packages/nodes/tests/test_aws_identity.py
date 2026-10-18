"""§17.13 how an AWS connection becomes keys, and how a role is tested: in
with this connection's External ID, and *refused* without one."""

from typing import Any

import pytest
from tamtree_nodes.functions import aws_identity
from tamtree_plugin_sdk import AwsCredentials, FunctionTrustError, IdentityUnavailable

KEYS = AwsCredentials(access_key_id="ASIA", secret_access_key="s", session_token="t")
ROLE = "arn:aws:iam::123456789012:role/tamtree-functions"
SESSION = "arn:aws:sts::123456789012:assumed-role/tamtree-functions/tamtree-connection-test"


def _patch(
    monkeypatch: pytest.MonkeyPatch, *, with_id: Exception | None, without_id: Exception | None
) -> None:
    def assumed_arn(role_arn: str, external_id: str, region: str, session_name: str) -> str:
        if with_id is not None:
            raise with_id
        return SESSION

    def assume_without(role_arn: str, region: str) -> None:
        if without_id is not None:
            raise without_id

    monkeypatch.setattr(aws_identity, "_assumed_arn", assumed_arn)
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
    # Names who it reached, as the access-keys Test names whose keys they are.
    assert message.startswith(f"connected as {SESSION} — ")


def test_the_assumed_arn_is_read_from_assume_role(monkeypatch: pytest.MonkeyPatch) -> None:
    def response(*_: object) -> dict[str, Any]:
        return {"Credentials": {}, "AssumedRoleUser": {"Arn": SESSION}}

    monkeypatch.setattr(aws_identity, "_assume_response", response)
    assert aws_identity._assumed_arn(ROLE, "x", "us-east-1", "t") == SESSION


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
    # The role usually exists by now; pasting its ARN is the first thing said.
    assert message.index("RoleArn output") < message.index("Set up the role in AWS")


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


async def test_each_purpose_gets_its_own_session(monkeypatch: pytest.MonkeyPatch) -> None:
    """A connection shared by Cloud Functions and Bedrock models assumes the
    role once per purpose, so CloudTrail names each session by what it is for
    rather than by whichever caller happened to fill the cache first."""
    aws_identity.clear_cache()
    sessions: list[str] = []

    def assume(role_arn: str, external_id: str, region: str, session_name: str) -> AwsCredentials:
        sessions.append(session_name)
        return KEYS

    monkeypatch.setattr(aws_identity, "_assume", assume)
    fields = {"role_arn": ROLE, "external_id": "x"}
    monkeypatch.setattr(aws_identity, "refuse_own_account", _no_refusal)
    for _ in range(2):
        await aws_identity.aws_credentials_for(
            "aws_role", fields, region="us-east-1", session_name="tamtree-run-1"
        )
        await aws_identity.aws_credentials_for(
            "aws_role", fields, region="us-east-1", session_name="tamtree-models", purpose="models"
        )
    assert sessions == ["tamtree-run-1", "tamtree-models"]
    aws_identity.clear_cache()


async def _no_refusal(role_arn: str) -> None:
    return None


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


LIGHTSAIL = "arn:aws:sts::852566774854:assumed-role/AmazonLightsailInstanceRole/i-04afb68f53111e94e"


def _sts_as(monkeypatch: pytest.MonkeyPatch, caller: str) -> None:
    """Every STS client is `caller`, and every AssumeRole is refused."""
    from botocore.exceptions import ClientError  # type: ignore[import-untyped]

    class FakeSts:
        def get_caller_identity(self) -> dict[str, Any]:
            return {"Arn": caller}

        def assume_role(self, **kwargs: Any) -> dict[str, Any]:
            raise ClientError({"Error": {"Code": "AccessDenied", "Message": "no"}}, "AssumeRole")

    monkeypatch.setattr(
        "tamtree_nodes.functions.aws_identity.boto3.client", lambda service, **kw: FakeSts()
    )


async def test_a_lightsail_instance_role_is_never_shown_as_the_principal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The keys never reached the box, so boto3 fell back to the role AWS gives
    # every Lightsail instance. Customers must not be told to trust it.
    _sts_as(monkeypatch, LIGHTSAIL)
    assert await aws_identity.caller_principal_arn() is None


async def test_a_refusal_under_a_lightsail_role_blames_the_identity_not_the_trust_policy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _sts_as(monkeypatch, LIGHTSAIL)
    ok, message = await aws_identity.probe_role(
        role_arn=ROLE, external_id="tamtree-abc", region="us-east-1"
    )
    assert not ok
    assert "AmazonLightsailInstanceRole" in message
    assert "AWS_ACCESS_KEY_ID" in message
    assert "sts:ExternalId" not in message


async def test_a_refusal_under_tamtrees_own_identity_still_names_the_trust_condition(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _sts_as(monkeypatch, "arn:aws:iam::123456789012:user/tamtree-server")
    ok, message = await aws_identity.probe_role(
        role_arn=ROLE, external_id="tamtree-abc", region="us-east-1"
    )
    assert not ok
    assert "sts:ExternalId = tamtree-abc" in message


# -- D-CF10 (T22): a role in Tamtree's own account, on hosted Tamtree ----------------

OWN = "arn:aws:iam::111122223333:role/internal-tooling"


def _hosted(monkeypatch: pytest.MonkeyPatch, principal: str = "") -> None:
    monkeypatch.setenv("TAMTREE_DEPLOYMENT_PROFILE", "hosted")
    monkeypatch.setenv("TAMTREE_AWS_PRINCIPAL_ARN", principal)
    aws_identity.clear_cache()


async def test_hosted_refuses_a_role_in_its_own_account_at_test_and_at_call(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _hosted(monkeypatch, "arn:aws:iam::111122223333:role/tamtree-worker")
    # Even a role that would pass the External ID probe: it is never assumed.
    _patch(monkeypatch, with_id=AssertionError("assumed"), without_id=AssertionError("probed"))
    ok, message = await aws_identity.probe_role(role_arn=OWN, external_id="x", region="us-east-1")
    assert not ok and "Tamtree's own AWS account" in message
    with pytest.raises(IdentityUnavailable, match="own AWS account"):
        await aws_identity.aws_credentials_for(
            "aws_role", {"role_arn": OWN, "external_id": "x"}, region="us-east-1", session_name="s"
        )
    # A customer's account is unaffected.
    _patch(monkeypatch, with_id=None, without_id=FunctionTrustError("refused", missing="x"))
    ok, _ = await aws_identity.probe_role(role_arn=ROLE, external_id="x", region="us-east-1")
    assert ok
    aws_identity.clear_cache()


async def test_hosted_learns_its_account_from_sts_when_not_pinned(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _hosted(monkeypatch)
    asked: list[str] = []

    async def caller() -> str:
        asked.append("sts")
        return "arn:aws:iam::111122223333:role/tamtree-worker"

    monkeypatch.setattr(aws_identity, "caller_principal_arn", caller)
    for _ in range(2):
        with pytest.raises(IdentityUnavailable, match="own AWS account"):
            await aws_identity.refuse_own_account(OWN)
    await aws_identity.refuse_own_account(ROLE)
    assert asked == ["sts"]  # asked once, then kept
    aws_identity.clear_cache()


async def test_hosted_fails_closed_when_its_account_is_unknown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _hosted(monkeypatch)

    async def nobody() -> None:
        return None

    monkeypatch.setattr(aws_identity, "caller_principal_arn", nobody)
    with pytest.raises(IdentityUnavailable, match="could not confirm"):
        await aws_identity.refuse_own_account(ROLE)
    aws_identity.clear_cache()


async def test_a_self_host_may_use_a_role_in_its_own_account(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TAMTREE_DEPLOYMENT_PROFILE", "self_host")
    monkeypatch.setenv("TAMTREE_AWS_PRINCIPAL_ARN", "arn:aws:iam::111122223333:role/tamtree-worker")
    await aws_identity.refuse_own_account(OWN)  # the one-account shape F1 ran on


# -- A3: a storage role's Test reaches each bucket it lists -------------------


def _buckets_answer(monkeypatch: pytest.MonkeyPatch, refused: dict[str, str]) -> list[str]:
    """Stub the assume and the per-bucket call; `refused` maps bucket → S3 code."""
    from botocore.exceptions import ClientError  # type: ignore[import-untyped]

    async def assume(**kwargs: Any) -> AwsCredentials:
        assert kwargs["purpose"] == "storage"
        return KEYS

    asked: list[str] = []

    def locate(keys: AwsCredentials, region: str, bucket: str) -> None:
        assert keys is KEYS
        asked.append(bucket)
        if bucket in refused:
            raise ClientError({"Error": {"Code": refused[bucket]}}, "GetBucketLocation")

    monkeypatch.setattr(aws_identity, "assume_role", assume)
    monkeypatch.setattr(aws_identity, "_locate_bucket", locate)
    return asked


async def test_a_storage_role_that_reaches_every_bucket_passes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked = _buckets_answer(monkeypatch, refused={})
    ok, message = await aws_identity.probe_buckets(
        role_arn=ROLE, external_id="x", region="us-east-1", buckets=["renders", "exports"]
    )
    assert ok
    assert asked == ["renders", "exports"]
    assert "renders, exports" in message


async def test_a_refused_bucket_is_named_beside_the_ones_that_answered(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _buckets_answer(monkeypatch, refused={"exports": "AccessDenied"})
    ok, message = await aws_identity.probe_buckets(
        role_arn=ROLE, external_id="x", region="us-east-1", buckets=["renders", "exports"]
    )
    assert not ok
    assert "exports (AccessDenied)" in message
    assert "it reaches renders" in message
    assert "BucketNames" in message


async def test_a_storage_role_with_no_buckets_listed_passes_and_says_to_list_them(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked = _buckets_answer(monkeypatch, refused={})
    ok, message = await aws_identity.probe_buckets(
        role_arn=ROLE, external_id="x", region="us-east-1", buckets=[]
    )
    assert ok and asked == []
    assert "list its buckets" in message
