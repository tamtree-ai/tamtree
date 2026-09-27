"""§17.13 how an `aws_role` connection becomes short-lived keys.

Tamtree assumes the customer's role from *its own* AWS identity — the worker's
role on hosted Tamtree, the instance role or environment on a self-host — with
the connection's generated ExternalId. The customer stores no keys, and the
role's trust policy names both Tamtree's principal and that one ExternalId, so
a second connection pointing at the same role cannot use it (the confused-deputy
guard AWS documents for exactly this shape).

Keys are cached per (role, ExternalId, region) until 80 % of their lifetime, in
worker memory only: one AssumeRole per role per ~12 minutes, not one per call.
"""

import asyncio
import threading
import time
from datetime import UTC, datetime

import boto3  # type: ignore[import-untyped]
from botocore.exceptions import BotoCoreError, ClientError  # type: ignore[import-untyped]
from tamtree_plugin_sdk import AwsCredentials, FunctionTrustError, IdentityUnavailable

__all__ = ["assume_role", "clear_cache"]

#: STS's floor, and plenty: a token is used within seconds of being minted.
_SESSION_S = 900
_REFRESH_AT = 0.8

_cache: dict[tuple[str, str, str], tuple[float, AwsCredentials]] = {}
_lock = threading.Lock()


def clear_cache() -> None:
    with _lock:
        _cache.clear()


async def assume_role(
    *, role_arn: str, external_id: str, region: str, session_name: str
) -> AwsCredentials:
    key = (role_arn, external_id, region)
    now = time.monotonic()
    with _lock:
        hit = _cache.get(key)
        if hit is not None and hit[0] > now:
            return hit[1]
    credentials = await asyncio.to_thread(_assume, role_arn, external_id, region, session_name[:64])
    with _lock:
        _cache[key] = (now + _SESSION_S * _REFRESH_AT, credentials)
    return credentials


def _assume(role_arn: str, external_id: str, region: str, session_name: str) -> AwsCredentials:
    try:
        sts = boto3.client(
            "sts", region_name=region, endpoint_url=f"https://sts.{region}.amazonaws.com"
        )
        issued = sts.assume_role(
            RoleArn=role_arn,
            RoleSessionName=session_name,
            ExternalId=external_id,
            DurationSeconds=_SESSION_S,
        )["Credentials"]
    except ClientError as error:
        code = error.response.get("Error", {}).get("Code", "")
        if code in ("AccessDenied", "AccessDeniedException"):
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
    expires = issued.get("Expiration")
    return AwsCredentials(
        access_key_id=issued["AccessKeyId"],
        secret_access_key=issued["SecretAccessKey"],
        session_token=issued["SessionToken"],
        expires_at=expires if isinstance(expires, datetime) else datetime.now(UTC),
    )
