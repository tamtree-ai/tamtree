"""P4.1 model layer (§WS3, §5): the LiteLLM Router built from `model_profiles`
rows, plus the test-connection probe behind the models UI.

This module deliberately imports **only** LiteLLM — no langchain — so the
server can import it for the models API without dragging the harness stack
into its import graph (§20.2 rule 3 forbids langchain outside `packages/ai`;
the `BaseChatModel` adapter lives in `providers.py`).

Profiles route by **name**: `router.acompletion(model=profile.name, …)`.
The reserved provider ``fake`` (the §13/D15 dev profile seeded by
`tamtree seed --dev`) is wired with a LiteLLM ``mock_response``, so it flows
through the exact same Router path with no key and no network.
"""

import functools
import json
import logging
import os
import re
import time
from decimal import Decimal, InvalidOperation
from typing import Any

from litellm.router import Router
from pydantic import BaseModel, Field
from tamtree_kernel.pricing import snapshot_catalog

from tamtree_ai.aws_role_credentials import ROLE_REFERENCE, AwsRoleReference
from tamtree_ai.aws_role_credentials import install as install_aws_role_credentials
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
    "HOST_MODEL_ENV",
    "MissingCredentialError",
    "ModelProfile",
    "TestConnectionResult",
    "bedrock_call_params",
    "bedrock_region",
    "billed_cost",
    "billed_cost_of_response",
    "build_router",
    "context_window",
    "forget_host_model_env",
    "is_role_backed",
    "missing_credential",
    "test_connection",
]

FAKE_PROVIDER = "fake"
FAKE_RESPONSE = "FakeModel reply"

# Profile params that are routing configuration, not sampling parameters.
_BASE_URL_KEYS = ("base_url", "api_base")


class ModelProfile(BaseModel):
    """One `model_profiles` row as the model layer consumes it. The resolved
    plaintext API key (if the profile has a credential) is injected by the
    caller — this layer never touches the credential store."""

    id: str
    name: str
    provider: str
    model: str
    params: dict[str, Any] = Field(default_factory=dict)
    api_key: str | None = None
    # Resolved secret call-params injected by the caller (e.g. Bedrock SigV4
    # keys for an `aws_sigv4` credential). Merged into the LiteLLM call after
    # `params`; like `api_key`, this layer never reads the credential store.
    credential_params: dict[str, str] = Field(default_factory=dict)
    #: A Bedrock profile that signs in through an `aws_role` connection: the
    #: role to assume, never keys. Not secret, so not in `credential_params`.
    aws_role: AwsRoleReference | None = None
    is_default: bool = False
    #: What this profile is *for* (P5.1) — `chat` | `embedding` | `rerank`.
    #: Read at pick time and at probe time, never inside a call: LiteLLM decides
    #: what a model can actually do, and a profile mislabelled here must not stop
    #: working. Defaults to `chat`, which is what every pre-P5.1 profile is.
    modality: str = "chat"


class TestConnectionResult(BaseModel):
    ok: bool
    message: str
    latency_ms: int
    #: Vector width, from an embedding probe only (P5.1). `None` for a chat or
    #: rerank profile, where the question has no answer — distinct from 0, which
    #: would claim the model returned an empty vector.
    dim: int | None = None


class MissingCredentialError(ValueError):
    """A profile that must bring its own credential has none stored. Raised
    before any call, so the provider is never reached at all."""


def context_window(profile: dict[str, Any] | ModelProfile) -> int | None:
    """How many input tokens the profile's model takes (knowledge-plugins D4).

    `params["context_window"]` wins, so a workspace can state it for a model
    LiteLLM does not know (a self-hosted one, a new release); otherwise
    LiteLLM's model catalogue, which is bundled and needs no network. `None`
    when neither knows — the caller picks a conservative default.
    """
    resolved = (
        profile if isinstance(profile, ModelProfile) else ModelProfile.model_validate(profile)
    )
    stated = resolved.params.get("context_window")
    if isinstance(stated, int) and not isinstance(stated, bool) and stated > 0:
        return stated
    return _catalogue_window(resolved.provider, resolved.model)


@functools.lru_cache(maxsize=256)
def _catalogue_window(provider: str, model: str) -> int | None:
    """LiteLLM's catalogue entry, once per model: the lookup is cheap, but an
    unknown model makes LiteLLM print its provider list every time."""
    import litellm

    for name in (f"{provider}/{model}", model):
        try:
            info = litellm.get_model_info(name)
        except Exception:
            continue
        window = info.get("max_input_tokens") or info.get("max_tokens")
        if isinstance(window, int) and window > 0:
            return window
    return None


def missing_credential(profile: ModelProfile) -> str | None:
    """Why this profile may not be called, or `None` when it may.

    A Bedrock profile with no stored access key would have LiteLLM sign the
    request with the **host's** AWS credential chain (`AWS_*` env, shared
    profile, instance role) — so a workspace's model would run on, and bill,
    the operator's AWS account, and the provider error it got back named the
    operator's IAM identity. There is no fallback: a Bedrock profile calls with
    its workspace's own keys, or its workspace's own role, or not at all."""
    if profile.provider != "bedrock":
        return None
    if profile.aws_role is not None:
        return None
    creds = profile.credential_params
    if creds.get("aws_access_key_id") and creds.get("aws_secret_access_key"):
        return None
    return (
        f"{profile.name} has no AWS access key or AWS role. Choose an AWS role"
        " connection, or add your own AWS access key ID and secret access key, to use"
        " Bedrock. If it used an AWS role connection, that connection was deleted."
    )


#: Where a Bedrock profile with no region of its own calls. A fixed default,
#: not the host's `AWS_REGION`: the region is part of the workspace's model,
#: and a blank one must mean the same thing on every install.
BEDROCK_DEFAULT_REGION = "us-east-1"


def bedrock_region(profile: ModelProfile) -> str:
    """The profile's own region — the credential's, then the plaintext
    param's (the same precedence as the merge below) — else the default."""
    return str(
        profile.credential_params.get("aws_region_name")
        or profile.params.get("aws_region_name")
        or BEDROCK_DEFAULT_REGION
    )


def bedrock_call_params(profile: ModelProfile) -> dict[str, Any]:
    """What a Bedrock call adds on top of the profile's stored credential, on
    every path to LiteLLM (the Router's deployments and the direct rerank).

    The region is the profile's own (`bedrock_region`). The session token is
    blank unless the profile stores one: LiteLLM fills a `None` token from
    `AWS_SESSION_TOKEN`, which belongs to the host (the object store may use
    it), and a host token on a workspace's long-term keys fails every call.
    An empty token is signed as none. Only the token: LiteLLM picks the role,
    profile and web-identity paths on `is not None`, so `""` there would
    select them.

    A role-backed profile carries its role reference, which the deployment hook
    swaps for keys on every call, and explicitly empty keys: a call the hook
    never saw is signed with nothing, so AWS refuses it, rather than with
    whatever LiteLLM finds on the host."""
    params: dict[str, Any] = {
        "aws_region_name": bedrock_region(profile),
        "aws_session_token": profile.credential_params.get("aws_session_token") or "",
    }
    if profile.aws_role is not None:
        params[ROLE_REFERENCE] = profile.aws_role.model_dump()
        params["aws_access_key_id"] = ""
        params["aws_secret_access_key"] = ""
        params["aws_session_token"] = ""
    return params


def is_role_backed(litellm_params: dict[str, Any]) -> bool:
    """Whether a deployment signs in through an AWS role: keys only on the
    async path, where the deployment hook runs."""
    return litellm_params.get(ROLE_REFERENCE) is not None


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


def billed_cost(value: Any) -> Decimal | None:
    """A provider's own cost figure as `Decimal`, or `None` if there isn't one.

    Via `str`, never `Decimal(float)`: the float carries binary noise that would
    land in the ledger as a false twentieth decimal place.
    """
    if value is None or isinstance(value, bool):
        return None
    try:
        cost = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None
    return cost if cost.is_finite() and cost >= 0 else None


def billed_cost_of_response(response: Any) -> Decimal | None:
    """The billed figure on a **non-streaming** LiteLLM response.

    LiteLLM parks it in a hidden-params header rather than on `usage`, so the
    streaming and non-streaming shapes need two readers — the streaming one
    reads `usage.cost` off the final frame. Populated with no request changes
    of ours: litellm's OpenRouter adapter always sends `usage: {include: true}`
    and puts what comes back here.

    Public, and in `models.py` rather than `nodes.py`, because the server's
    judge-style gateways need it too. Five of them (code generation, schema
    inference, skill generation, the eval judge and the guardrail judge) made a
    non-streaming call, read the token counts off the response, and ledgered
    with no cost — dropping a figure that was sitting on the same object and
    falling through to the estimated `catalog` rung for spend the provider had
    already told us the price of. They reach it by the same lazy
    `from tamtree_ai.models import …` line they already use for `build_router`.
    """
    hidden = getattr(response, "_hidden_params", None) or {}
    headers = hidden.get("additional_headers") or {} if isinstance(hidden, dict) else {}
    if not isinstance(headers, dict):
        return None
    return billed_cost(headers.get("llm_provider-x-litellm-response-cost"))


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
