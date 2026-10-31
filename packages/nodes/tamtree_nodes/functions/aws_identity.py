"""§17.13 how an `aws_role` connection becomes short-lived keys.

Tamtree assumes the customer's role from *its own* AWS identity — the worker's
role on hosted Tamtree, the instance role or environment on a self-host — with
the connection's generated ExternalId. The customer stores no keys, and the
role's trust policy names both Tamtree's principal and that one ExternalId, so
a second connection pointing at the same role cannot use it (the confused-deputy
guard AWS documents for exactly this shape).

Keys are cached per (role, ExternalId, region, purpose) until 80 % of their
lifetime, in worker memory only: one AssumeRole per role per ~12 minutes, not
one per call. The purpose keeps a connection shared by Cloud Functions and
Bedrock models in two sessions, so CloudTrail names each by what it is for
(the session name is fixed at the AssumeRole, and the cache ignores it).
"""

import asyncio
import os
import re
import threading
import time
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from tamtree_plugin_sdk import AwsCredentials, FunctionTrustError, IdentityUnavailable

from tamtree_nodes.aws_regions import available_regions

__all__ = [
    "assume_role",
    "aws_credentials_for",
    "caller_principal_arn",
    "clear_cache",
    "probe_buckets",
    "probe_keys",
    "probe_role",
    "refuse_own_account",
]

#: STS's floor, and plenty: a token is used within seconds of being minted.
_SESSION_S = 900
_REFRESH_AT = 0.8

_cache: dict[tuple[str, str, str, str], tuple[float, AwsCredentials]] = {}
_lock = threading.Lock()


def clear_cache() -> None:
    global _own_account
    with _lock:
        _cache.clear()
    _own_account = None


async def assume_role(
    *,
    role_arn: str,
    external_id: str,
    region: str,
    session_name: str,
    purpose: str = "functions",
    duration_s: int | None = None,
) -> AwsCredentials:
    """Keys for the role, cached as the module docstring says.

    `duration_s` asks for a fresh session of that length instead, never cached:
    a presigned link dies with the session that signed it, so a link meant to
    last an hour cannot be signed with cached keys that have three minutes
    left. Clamped to STS's 900 s floor; the role's MaxSessionDuration is the
    ceiling, and AWS refuses anything past it."""
    if duration_s is not None:
        return await asyncio.to_thread(
            _assume, role_arn, external_id, region, session_name[:64], max(_SESSION_S, duration_s)
        )
    key = (role_arn, external_id, region, purpose)
    now = time.monotonic()
    with _lock:
        hit = _cache.get(key)
        if hit is not None and hit[0] > now:
            return hit[1]
    credentials = await asyncio.to_thread(_assume, role_arn, external_id, region, session_name[:64])
    with _lock:
        _cache[key] = (now + _SESSION_S * _REFRESH_AT, credentials)
    return credentials


#: The regions botocore knows STS in — data shipped with botocore, never a user
#: string. Read once, without importing boto3 (MO6): boto3 and botocore load on
#: the first call that needs AWS, inside the function that makes it.
STS_REGIONS: frozenset[str] = frozenset(available_regions("sts"))


def _sts(region: str, keys: AwsCredentials | None = None) -> Any:
    """An STS client for `region`, which must be a region botocore lists.

    The region becomes the endpoint's hostname, and on the connection Test it is
    the connection's free-text default region. Unchecked, `attacker.example/`
    would make the endpoint `https://sts.attacker.example/…`, and Tamtree would
    send a request signed with its own AWS identity to a host the editor chose."""
    import boto3  # type: ignore[import-untyped]

    if region not in STS_REGIONS:
        raise IdentityUnavailable(f"{region!r} is not an AWS region")
    signing = (
        {}
        if keys is None
        else {
            "aws_access_key_id": keys.access_key_id,
            "aws_secret_access_key": keys.secret_access_key,
            "aws_session_token": keys.session_token,
        }
    )
    return boto3.client(
        "sts", region_name=region, endpoint_url=f"https://sts.{region}.amazonaws.com", **signing
    )


def _assume_response(
    role_arn: str,
    external_id: str,
    region: str,
    session_name: str,
    duration_s: int = _SESSION_S,
) -> dict[str, Any]:
    from botocore.exceptions import BotoCoreError, ClientError  # type: ignore[import-untyped]

    sts = _sts(region)
    try:
        return dict(
            sts.assume_role(
                RoleArn=role_arn,
                RoleSessionName=session_name,
                ExternalId=external_id,
                DurationSeconds=duration_s,
            )
        )
    except ClientError as error:
        code = error.response.get("Error", {}).get("Code", "")
        if code in ("AccessDenied", "AccessDeniedException"):
            # Only on a refusal, so a working role costs no extra call: a
            # Tamtree running as a provider-managed role would otherwise send
            # the customer to fix a trust policy that was never the problem.
            provider = _provider_identity()
            if provider is not None:
                raise IdentityUnavailable(NOT_OUR_IDENTITY.format(arn=provider)) from error
            raise FunctionTrustError(
                f"Tamtree could not assume {role_arn}.",
                missing=(
                    f"a trust policy on {role_arn} that allows Tamtree's AWS principal "
                    f"with the condition sts:ExternalId = {external_id}"
                ),
            ) from error
        raise IdentityUnavailable(f"AssumeRole failed ({code or 'unknown error'})") from error
    except BotoCoreError as error:
        # No base identity at all (a self-host with no instance role or
        # environment keys), or STS unreachable.
        raise IdentityUnavailable(
            f"this Tamtree has no AWS identity to assume {role_arn} from ({type(error).__name__})"
        ) from error


def _assume(
    role_arn: str,
    external_id: str,
    region: str,
    session_name: str,
    duration_s: int = _SESSION_S,
) -> AwsCredentials:
    issued = _assume_response(role_arn, external_id, region, session_name, duration_s)[
        "Credentials"
    ]
    expires = issued.get("Expiration")
    return AwsCredentials(
        access_key_id=issued["AccessKeyId"],
        secret_access_key=issued["SecretAccessKey"],
        session_token=issued["SessionToken"],
        expires_at=expires if isinstance(expires, datetime) else datetime.now(UTC),
    )


def _assumed_arn(role_arn: str, external_id: str, region: str, session_name: str) -> str:
    """Who the connection Test reached: the assumed-role session's ARN, the
    role's counterpart to the access-keys Test naming whose keys they are."""
    response = _assume_response(role_arn, external_id, region, session_name)
    return str(response.get("AssumedRoleUser", {}).get("Arn") or role_arn)


async def aws_credentials_for(
    credential_type: str,
    fields: Mapping[str, str],
    *,
    region: str,
    session_name: str,
    purpose: str = "functions",
    duration_s: int | None = None,
) -> AwsCredentials:
    """Keys for one region from one connection — the node's and the server's
    single answer: an assumed role on `aws_role`, the stored keys on
    `aws_sigv4`. `purpose` separates cached role sessions (`functions`,
    `models`)."""
    if credential_type == "aws_role":
        role_arn = fields.get("role_arn", "").strip()
        external_id = fields.get("external_id", "").strip()
        if not role_arn:
            raise IdentityUnavailable(NO_ROLE_ARN)
        if not external_id:
            raise IdentityUnavailable("this AWS role connection has no External ID")
        await refuse_own_account(role_arn)
        return await assume_role(
            role_arn=role_arn,
            external_id=external_id,
            region=region,
            session_name=session_name,
            purpose=purpose,
            duration_s=duration_s,
        )
    if credential_type == "aws_sigv4":
        key_id = fields.get("aws_access_key_id", "").strip()
        secret = fields.get("aws_secret_access_key", "").strip()
        if not key_id or not secret:
            raise IdentityUnavailable("this AWS connection has no access keys")
        return AwsCredentials(
            access_key_id=key_id,
            secret_access_key=secret,
            session_token=fields.get("aws_session_token") or None,
        )
    raise IdentityUnavailable(f"a {credential_type} connection has no AWS identity")


# The role usually exists by the time someone reads this — the stack is
# deployed and only the paste is missing — so that case comes first.
NO_ROLE_ARN = (
    "this AWS role connection has no role ARN yet. If you have created the role, paste the "
    "stack's RoleArn output here; if not, create it with 'Set up the role in AWS' on the "
    "connection"
)


async def probe_keys(fields: Mapping[str, str], *, region: str) -> tuple[bool, str]:
    """A connection test for `aws_sigv4` access keys: who AWS says they are.

    GetCallerIdentity needs no permission, so this proves the keys are live, not
    that they may call Lambda or Bedrock. Saying whose keys they are lets the
    person check that against the policy they attached."""
    try:
        keys = await aws_credentials_for("aws_sigv4", fields, region=region, session_name="")
        arn = await asyncio.to_thread(_caller_arn, keys, region)
    except IdentityUnavailable as error:
        return False, str(error)
    return True, f"connected as {arn}"


def _caller_arn(keys: AwsCredentials, region: str) -> str:
    from botocore.exceptions import BotoCoreError, ClientError  # type: ignore[import-untyped]

    sts = _sts(region, keys)
    try:
        return str(sts.get_caller_identity()["Arn"])
    except ClientError as error:
        code = error.response.get("Error", {}).get("Code", "")
        raise IdentityUnavailable(f"AWS refused these keys ({code or 'unknown error'})") from error
    except BotoCoreError as error:
        raise IdentityUnavailable(f"could not reach AWS ({type(error).__name__})") from error


async def probe_role(*, role_arn: str, external_id: str, region: str) -> tuple[bool, str]:
    """A connection test for an `aws_role`: the role must let Tamtree in *with*
    the External ID and refuse it *without* one.

    The second half is the one that matters. A trust policy that names
    Tamtree's principal but forgets the `sts:ExternalId` condition can be
    assumed by any Tamtree tenant who learns the role's ARN — the confused
    deputy the External ID exists to stop — and nothing else would notice.
    """
    if not role_arn:
        return False, NO_ROLE_ARN
    try:
        await refuse_own_account(role_arn)
    except IdentityUnavailable as error:
        return False, str(error)
    try:
        reached = await asyncio.to_thread(
            _assumed_arn, role_arn, external_id, region, "tamtree-connection-test"
        )
    except FunctionTrustError as error:
        return False, f"{error} Add {error.missing}."
    except IdentityUnavailable as error:
        return False, str(error)
    try:
        await asyncio.to_thread(_assume_without_external_id, role_arn, region)
    except FunctionTrustError:
        return True, f"connected as {reached} — the role requires this connection's External ID"
    except IdentityUnavailable as error:
        return False, f"could not finish the check: {error}"
    return False, (
        f"{role_arn} lets Tamtree in without an External ID, so any Tamtree workspace that "
        "learns its ARN could use it. Add the condition sts:ExternalId to its trust policy."
    )


async def probe_buckets(
    *, role_arn: str, external_id: str, region: str, buckets: list[str]
) -> tuple[bool, str]:
    """The rest of a storage role's Test, once `probe_role` has passed: the role
    must reach each bucket the connection lists.

    GetBucketLocation, which the storage template grants on every listed bucket
    whatever its key prefix, so a role held to `jobs/` still answers. It proves
    the bucket is in the role's policy and exists, not that a given key can be
    read."""
    from botocore.exceptions import BotoCoreError, ClientError  # type: ignore[import-untyped]

    if not buckets:
        return True, (
            "the role works; list its buckets on the connection so Test can check that "
            "it reaches them"
        )
    try:
        keys = await assume_role(
            role_arn=role_arn,
            external_id=external_id,
            region=region,
            session_name="tamtree-connection-test",
            purpose="storage",
        )
    except (FunctionTrustError, IdentityUnavailable) as error:
        return False, str(error)
    answered: list[str] = []
    refused: list[str] = []
    for bucket in buckets:
        try:
            await asyncio.to_thread(_locate_bucket, keys, region, bucket)
        except ClientError as error:
            code = error.response.get("Error", {}).get("Code", "") or "unknown error"
            refused.append(f"{bucket} ({code})")
        except BotoCoreError as error:
            return False, f"could not reach S3 ({type(error).__name__})"
        else:
            answered.append(bucket)
    if not refused:
        return True, f"the role reaches {', '.join(answered)}"
    trust = FunctionTrustError(
        f"The role was refused by {', '.join(refused)}"
        + (f"; it reaches {', '.join(answered)}." if answered else "."),
        missing=(
            "each bucket to the storage stack's BucketNames (redeploy it), and check the "
            "names on this connection"
        ),
    )
    return False, f"{trust} Add {trust.missing}."


def _locate_bucket(keys: AwsCredentials, region: str, bucket: str) -> None:
    import boto3  # type: ignore[import-untyped]

    s3 = boto3.client(
        "s3",
        region_name=region,
        aws_access_key_id=keys.access_key_id,
        aws_secret_access_key=keys.secret_access_key,
        aws_session_token=keys.session_token,
    )
    s3.get_bucket_location(Bucket=bucket)


def _assume_without_external_id(role_arn: str, region: str) -> None:
    from botocore.exceptions import BotoCoreError, ClientError  # type: ignore[import-untyped]

    sts = _sts(region)
    try:
        sts.assume_role(
            RoleArn=role_arn,
            RoleSessionName="tamtree-external-id-probe",
            DurationSeconds=_SESSION_S,
        )
    except ClientError as error:
        code = error.response.get("Error", {}).get("Code", "")
        if code in ("AccessDenied", "AccessDeniedException"):
            raise FunctionTrustError("refused", missing="sts:ExternalId") from error
        raise IdentityUnavailable(f"AssumeRole failed ({code or 'unknown error'})") from error
    except BotoCoreError as error:
        raise IdentityUnavailable(type(error).__name__) from error


#: The account in an IAM or STS ARN (a role, a user, an assumed-role session).
_ACCOUNT = re.compile(r"^arn:aws[\w-]*:(?:iam|sts)::(\d{12}):")
_PRINCIPAL_ENV = "TAMTREE_AWS_PRINCIPAL_ARN"
_PROFILE_ENV = "TAMTREE_DEPLOYMENT_PROFILE"
_own_account: str | None = None

OWN_ACCOUNT = (
    "this role is in Tamtree's own AWS account, which hosted Tamtree does not assume roles in. "
    "Create the role in your own AWS account"
)


async def refuse_own_account(role_arn: str) -> None:
    """D-CF10 (T22): on hosted Tamtree, refuse a role in Tamtree's own account.

    Such a role is the operator's, not a tenant's. One whose trust policy names
    Tamtree's principal without an `sts:ExternalId` condition (common for
    internal tooling) would otherwise hand any tenant who learns its ARN that
    role's rights. A self-host running Tamtree and its functions in one account
    is the legitimate shape, so only the hosted profile refuses — read per
    call, like `runtime_base.is_hosted_profile`. On hosted, an account that
    cannot be established fails closed."""
    if os.environ.get(_PROFILE_ENV, "self_host").strip().lower() != "hosted":
        return
    matched = _ACCOUNT.match(role_arn.strip())
    if matched is None:
        return  # not a role ARN at all; AssumeRole refuses it on its own
    own = await _own_account_id()
    if own is None:
        raise IdentityUnavailable(
            "Tamtree could not confirm which AWS account it runs in, so it will not assume "
            "roles yet"
        )
    if matched.group(1) == own:
        raise IdentityUnavailable(OWN_ACCOUNT)


async def _own_account_id() -> str | None:
    """The pinned principal's account, else STS's answer, kept once known."""
    global _own_account
    pinned = _ACCOUNT.match(os.environ.get(_PRINCIPAL_ENV, "").strip())
    if pinned is not None:
        return pinned.group(1)
    if _own_account is None:
        found = _ACCOUNT.match(await caller_principal_arn() or "")
        _own_account = None if found is None else found.group(1)
    return _own_account


_ASSUMED = re.compile(r"^arn:(aws[\w-]*):sts::(\d{12}):assumed-role/([^/]+)/.+$")

#: Roles AWS attaches to a service's instances from an account of its own.
#: Lightsail gives every instance one, so boto3 falls back to it whenever the
#: operator's keys do not reach the process. No operator can grant it
#: `sts:AssumeRole`, and it is not this Tamtree's alone: shown as the principal,
#: it would have customers trust a role AWS shares across Lightsail instances.
_PROVIDER_ROLES = frozenset({"AmazonLightsailInstanceRole"})

NOT_OUR_IDENTITY = (
    "this Tamtree is running as {arn}, a role AWS gives the host itself, not an AWS identity "
    "of its own. Its operator must give it one: an IAM user's AWS_ACCESS_KEY_ID and "
    "AWS_SECRET_ACCESS_KEY in the environment of the api and the worker"
)


def _is_provider_role(arn: str) -> bool:
    matched = _ASSUMED.match(arn)
    return matched is not None and matched.group(3) in _PROVIDER_ROLES


def _provider_identity() -> str | None:
    """The ARN this process runs as when that is a provider-managed role."""
    import boto3  # type: ignore[import-untyped]
    from botocore.exceptions import BotoCoreError, ClientError  # type: ignore[import-untyped]

    try:
        arn = str(boto3.client("sts").get_caller_identity()["Arn"])
    except (ClientError, BotoCoreError):
        return None
    return arn if _is_provider_role(arn) else None


async def caller_principal_arn() -> str | None:
    """The principal a customer's trust policy must name: this Tamtree's own
    AWS identity, as a role ARN. `None` when there is none to report, which
    includes a provider-managed role (`_PROVIDER_ROLES`): no principal is
    better than one no customer should trust."""

    def _who() -> str | None:
        import boto3  # type: ignore[import-untyped]
        from botocore.exceptions import BotoCoreError, ClientError  # type: ignore[import-untyped]

        try:
            arn = boto3.client("sts").get_caller_identity()["Arn"]
        except (ClientError, BotoCoreError):
            return None
        if _is_provider_role(arn):
            return None
        matched = _ASSUMED.match(arn)
        if matched:
            partition, account, role = matched.groups()
            return f"arn:{partition}:iam::{account}:role/{role}"
        return str(arn)

    return await asyncio.to_thread(_who)
