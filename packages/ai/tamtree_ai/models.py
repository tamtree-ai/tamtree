"""P4.1 model layer (§WS3, §5): the LiteLLM Router built from `model_profiles`
rows, plus the test-connection probe behind the models UI.

The profile shape and the litellm-free rules live in `model_types.py` (MO9)
and are re-exported here, so plugin discovery can read them without litellm.

This module deliberately imports **only** LiteLLM — no langchain — so the
server can import it for the models API without dragging the harness stack
into its import graph (§20.2 rule 3 forbids langchain outside `packages/ai`;
the `BaseChatModel` adapter lives in `providers.py`).

Profiles route by **name**: `router.acompletion(model=profile.name, …)`.
The reserved provider ``fake`` (the §13/D15 dev profile seeded by
`tamtree seed --dev`) is wired with a LiteLLM ``mock_response``, so it flows
through the exact same Router path with no key and no network.
"""

import json
import logging
import os
import re
import time
from typing import Any

from litellm.router import Router
from pydantic import BaseModel
from tamtree_kernel.pricing import snapshot_catalog

from tamtree_ai.aws_role_credentials import install as install_aws_role_credentials
from tamtree_ai.model_types import (
    BEDROCK_DEFAULT_REGION,
    FAKE_PROVIDER,
    FAKE_RESPONSE,
    MissingCredentialError,
    ModelProfile,
    bedrock_call_params,
    bedrock_region,
    billed_cost,
    billed_cost_of_response,
    is_role_backed,
    missing_credential,
)
from tamtree_ai.openrouter_cost import install as install_openrouter_cost_capture

logger = logging.getLogger(__name__)

# Before `build_router` below can run — which is to say before any `Router`
# exists in this process, since this module is the only place one is built.
# `Router.__init__` registers every routed model into the process-global
# `litellm.model_cost` at zero rates, which silently turned the pricing
# ladder's catalog rung into a $0 answer labelled `catalog`. The rung reads a
# copy taken here instead; see `tamtree_kernel.pricing.snapshot_catalog`.
snapshot_catalog()

# The other half of the same defect, at the other end of the call: OpenRouter
# returns what it charged, and LiteLLM drops that figure from every *streamed*
# response before a caller can read it, leaving the estimated catalog rung to
# price traffic the provider had already priced. Installed here, beside the
# snapshot, because both compensate for LiteLLM and both must be in place
# before a call is made.
install_openrouter_cost_capture()

# A role-backed Bedrock profile carries a role reference, not keys; this hook
# swaps it for fresh keys on every call (`aws_role_credentials`). Before any
# call, for the same reason as the two above.
install_aws_role_credentials()

#: The environment LiteLLM reads when a call leaves a setting blank — keys,
#: endpoints and identities that belong to whoever runs this process, not to
#: the workspace whose model is being called. Nothing else in Tamtree reads
#: them. `AWS_*` credentials and `AWS_REGION` are not here: the object store
#: and Cloud Function roles use them, and every Bedrock call passes its own
#: keys and region explicitly (`missing_credential`, `BEDROCK_DEFAULT_REGION`).
#: The one standard name a Bedrock call could still inherit, `AWS_SESSION_TOKEN`,
#: is blanked per call instead (`bedrock_call_params`).
HOST_MODEL_ENV = (
    "ANTHROPIC_API_KEY",
    "ANTHROPIC_AUTH_TOKEN",
    "ANTHROPIC_API_BASE",
    "ANTHROPIC_BASE_URL",
    "OPENAI_API_KEY",
    "OPENAI_API_BASE",
    "OPENAI_BASE_URL",
    "OPENAI_ORGANIZATION",
    "OPENAI_PROJECT",
    "OPENAI_LIKE_API_KEY",
    "OPENAI_LIKE_API_BASE",
    "OPENROUTER_API_KEY",
    "OPENROUTER_API_BASE",
    "OR_API_KEY",
    "OLLAMA_API_KEY",
    "OLLAMA_API_BASE",
    # Sent as a bearer header *instead of* the profile's SigV4 keys.
    "AWS_BEARER_TOKEN_BEDROCK",
    "AWS_BEDROCK_RUNTIME_ENDPOINT",
    # LiteLLM's own names, read by neither botocore nor boto3. Any one of them
    # turns a workspace's keyed call into the host's: a profile, a role to
    # assume, a web identity, or an STS endpoint and external ID to assume with.
    "AWS_REGION_NAME",
    "AWS_SESSION_NAME",
    "AWS_PROFILE_NAME",
    "AWS_ROLE_NAME",
    "AWS_WEB_IDENTITY_TOKEN",
    "AWS_STS_ENDPOINT",
    "AWS_EXTERNAL_ID",
)


def forget_host_model_env() -> list[str]:
    """Drop `HOST_MODEL_ENV` from this process, so a profile's blank setting
    can never be filled from the host's environment. Returns what it dropped
    — the operator's log line, never the values."""
    dropped = [name for name in HOST_MODEL_ENV if os.environ.pop(name, None) is not None]
    if dropped:
        logger.warning(
            "ignoring model-provider settings in the environment (%s): a model "
            "profile carries its own key and address, never the host's",
            ", ".join(dropped),
        )
    return dropped


# Before any Router exists, for the same reason as the two above.
forget_host_model_env()

__all__ = [
    "BEDROCK_DEFAULT_REGION",
    "FAKE_PROVIDER",
    "FAKE_RESPONSE",
    "HOST_MODEL_ENV",
    "MissingCredentialError",
    "ModelProfile",
    "TestConnectionResult",
    "bedrock_call_params",
    "bedrock_region",
    "billed_cost",
    "billed_cost_of_response",
    "build_router",
    "forget_host_model_env",
    "is_role_backed",
    "missing_credential",
    "test_connection",
]


class TestConnectionResult(BaseModel):
    ok: bool
    message: str
    latency_ms: int
    #: Vector width, from an embedding probe only (P5.1). `None` for a chat or
    #: rerank profile, where the question has no answer — distinct from 0, which
    #: would claim the model returned an empty vector.
    dim: int | None = None


# Profile params that are routing configuration, not sampling parameters.
_BASE_URL_KEYS = ("base_url", "api_base")


def _litellm_params(profile: ModelProfile) -> dict[str, Any]:
    if (reason := missing_credential(profile)) is not None:
        raise MissingCredentialError(reason)
    params = dict(profile.params)
    api_base = None
    for key in _BASE_URL_KEYS:
        api_base = params.pop(key, api_base)
    litellm_params: dict[str, Any] = {
        "model": f"{profile.provider}/{profile.model}",
        **params,
        # Credential params (e.g. Bedrock SigV4 keys) win on key collision —
        # a stored `aws_region_name` overrides one in plaintext `params`.
        **profile.credential_params,
    }
    if api_base is not None:
        litellm_params["api_base"] = api_base
    if profile.api_key is not None:
        litellm_params["api_key"] = api_key_str(profile.api_key)
    if profile.provider == "bedrock":
        litellm_params.update(bedrock_call_params(profile))
    if profile.provider == FAKE_PROVIDER:
        # Same Router path, zero network: LiteLLM short-circuits the call.
        # A profile param `mock_response` scripts the reply (P4.2 structured
        # nodes + §13 FakeModel scripting); the default is the fixed string.
        litellm_params["model"] = f"openai/{profile.model}"
        litellm_params.setdefault("mock_response", FAKE_RESPONSE)
        litellm_params.setdefault("api_key", "fake-key")
    return litellm_params


def api_key_str(key: str) -> str:
    return key.strip()


def model_list(profiles: list[ModelProfile]) -> list[dict[str, Any]]:
    """The LiteLLM Router `model_list` for a set of profiles (routed by
    profile name, so two profiles may point at the same provider model with
    different keys or params)."""
    return [
        {"model_name": profile.name, "litellm_params": _litellm_params(profile)}
        for profile in profiles
    ]


def build_router(profiles: list[ModelProfile]) -> Router:
    """The only place a Router is constructed (§5.1). LL2/D9: routing and
    fallover are rebuilt OUTSIDE LiteLLM (the `CascadingChatModel` fails over
    across profiles, `cascade.py`), so LiteLLM's own per-deployment cooldown
    adds no value here and could black-hole a single-deployment profile after
    a 429 burst (LL3 — a cooled-down lone deployment surfaces as "no
    deployments available", which the cascade can't fail over). `Router`
    already skips cooldown when a model-group has one deployment at the pinned
    1.91.0 (pinned by `test_router_single_deployment_never_black_holes`);
    `disable_cooldowns=True` makes that guarantee explicit and bump-proof —
    every call reaches the provider, and the cascade decides fallover."""
    return Router(model_list=model_list(profiles), disable_cooldowns=True)


_URL_RE = re.compile(r"https?://\S+")
#: The provider's own sentence inside a JSON error body (`"Message"` is AWS's
#: spelling, `"message"` everyone else's).
_PROVIDER_MESSAGE_RE = re.compile(r'"[Mm]essage"\s*:\s*"((?:[^"\\]|\\.)*)"')
#: LiteLLM's wrapping: `litellm.APIConnectionError: BedrockException - …`.
_LITELLM_PREFIX_RE = re.compile(r"^(?:litellm\.\w+:\s*|\w+Error:\s*|\w+Exception\s*-\s*)+")
#: …and its router bookkeeping after the provider's text.
_LITELLM_SUFFIX_RE = re.compile(
    r"\s*(?:Received Model Group=|Available Model Group Fallbacks=|LiteLLM Retried:).*$",
    re.DOTALL,
)
#: The account field of an AWS ARN (`arn:aws:iam::123456789012:user/x`).
_ARN_ACCOUNT_RE = re.compile(r"\b(arn:aws[\w-]*:[\w-]*:[\w-]*:)\d{12}(?=:)")


def _sanitize_error(error: Exception) -> str:
    """LL6: a provider error is shown on the models UI to the workspace, so it
    keeps the provider's human-readable sentence and drops the plumbing — the
    request URL (`api_base`), LiteLLM's exception wrapping and retry
    bookkeeping, and the account id in any AWS ARN. The resource and action
    stay: they are what the user's IAM policy has to name."""
    text = str(error)
    match = _PROVIDER_MESSAGE_RE.search(text)
    if match is not None:
        try:
            text = json.loads(f'"{match.group(1)}"')
        except ValueError:
            text = match.group(1)
    else:
        text = _LITELLM_SUFFIX_RE.sub("", _LITELLM_PREFIX_RE.sub("", text.strip()))
    text = _ARN_ACCOUNT_RE.sub(r"\1[account]", _URL_RE.sub("[endpoint]", text))
    # Collapse the whitespace an excised URL can leave behind.
    return re.sub(r"\s{2,}", " ", text).strip() or type(error).__name__


async def test_connection(profile: ModelProfile) -> TestConnectionResult:
    """The models-UI "Test connection" probe, in the shape the profile claims.

    A chat completion for a chat (or rerank) profile; **one embedding call for
    an embedding profile** (P5.1). Probing an embedding model with a completion
    is not a stricter test, it is the wrong test: it fails every time, with a
    provider message about chat that names nothing the user did wrong. The
    embedding probe also answers the question the chat probe never could — the
    vector width — which is what makes the P3.4 drift guard predictable rather
    than a surprise at the next re-index.

    `rerank` stays on the completion probe deliberately: `arerank` needs real
    documents to score, so a synthetic probe would be testing the fixture. The
    profile still has to reach the provider, which is what the probe is for.

    Failures come back as a result, not an exception — the UI shows the
    provider's message in plain language (URLs stripped, LL6)."""
    started = time.monotonic()
    dim: int | None = None
    try:
        # Router construction validates the provider — an unknown provider
        # fails here, before any call, and must surface as a result too.
        router = build_router([profile])
        if profile.modality == "embedding":
            response = await router.aembedding(model=profile.name, input=["ping"])
            vectors = [row["embedding"] for row in response.data]
            dim = len(vectors[0]) if vectors else 0
        else:
            await router.acompletion(
                model=profile.name,
                messages=[{"role": "user", "content": "ping"}],
                max_tokens=1,
            )
    except Exception as error:  # provider errors are the expected failure mode
        latency_ms = int((time.monotonic() - started) * 1000)
        return TestConnectionResult(ok=False, message=_sanitize_error(error), latency_ms=latency_ms)
    latency_ms = int((time.monotonic() - started) * 1000)
    return TestConnectionResult(ok=True, message="connected", latency_ms=latency_ms, dim=dim)
