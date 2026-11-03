"""Provider errors built from LiteLLM's own classes, wrapped the way LiteLLM
wraps them — so a test of the translation (`models.provider_failure`) is a
test against what a real call raises, not against a string that looks like it.

`bedrock_marketplace_denial` is the chain from the run that prompted the
translation (crew run `01a1a36a-6dda-7c59-986e-b8f36fea30c1`): a Bedrock 403
that LiteLLM files under `APIConnectionError`, with a status of 500."""

import json
from itertools import pairwise

import httpx
from litellm import exceptions as litellm_exceptions
from litellm.llms.bedrock.common_utils import BedrockError
from litellm.llms.custom_httpx.http_handler import MaskedHTTPStatusError

__all__ = [
    "MARKETPLACE_DENIAL",
    "bedrock_marketplace_denial",
    "context_window_exceeded",
    "invalid_api_key",
    "model_not_found",
    "rate_limited",
]

#: The provider's sentence, verbatim from the incident.
MARKETPLACE_DENIAL = (
    "Model access is denied due to IAM user or service role is not authorized to perform"
    " the required AWS Marketplace actions (aws-marketplace:ViewSubscriptions,"
    " aws-marketplace:Subscribe) to enable access to this model. Refer to the Amazon"
    " Bedrock documentation for further details. Your AWS Marketplace subscription for"
    " this model cannot be completed at this time. If you recently fixed this issue, try"
    " again after 5 minutes."
)

_BEDROCK_URL = (
    "https://bedrock-runtime.us-east-1.amazonaws.com/model/"
    "us.anthropic.claude-haiku-4-5-20251001-v1:0/converse"
)


def _chained(*links: BaseException) -> BaseException:
    """`links` outermost first, each raised `from` the next."""
    for outer, inner in pairwise(links):
        outer.__cause__ = inner
    return links[0]


def bedrock_marketplace_denial(group: str = "Bedrock_Haiku") -> Exception:
    """APIConnectionError → APIConnectionError → BedrockError →
    MaskedHTTPStatusError → httpx.HTTPStatusError (403), as LiteLLM 1.91.0
    raised it after two retries."""
    body = json.dumps({"message": MARKETPLACE_DENIAL})
    request = httpx.Request("POST", _BEDROCK_URL)
    response = httpx.Response(403, request=request, content=body.encode())
    raw = httpx.HTTPStatusError(
        f"Client error '403 Forbidden' for url '{_BEDROCK_URL}'", request=request, response=response
    )
    masked = MaskedHTTPStatusError(raw, text=body)
    bedrock = BedrockError(status_code=403, message=body)
    inner = litellm_exceptions.APIConnectionError(
        message=f"BedrockException - {body}", llm_provider="bedrock", model=group
    )
    outer = litellm_exceptions.APIConnectionError(
        message=(
            f"BedrockException - {body}. Received Model Group={group}\n"
            "Available Model Group Fallbacks=None"
        ),
        llm_provider="bedrock",
        model=group,
        num_retries=2,
        max_retries=2,
    )
    chained = _chained(outer, inner, bedrock, masked, raw)
    assert isinstance(chained, Exception)
    return chained


def invalid_api_key() -> Exception:
    """A 401 from OpenAI: the key is wrong."""
    return litellm_exceptions.AuthenticationError(
        message="AuthenticationError: OpenAIException - Incorrect API key provided.",
        llm_provider="openai",
        model="gpt-5",
    )


def rate_limited() -> Exception:
    """A 429 from OpenRouter."""
    return litellm_exceptions.RateLimitError(
        message="OpenrouterException - Rate limit exceeded: free-models-per-min.",
        llm_provider="openrouter",
        model="anthropic/claude-haiku-4.5",
    )


def context_window_exceeded() -> Exception:
    """A 400 from Anthropic: the prompt was longer than the model takes."""
    return litellm_exceptions.ContextWindowExceededError(
        message="AnthropicException - prompt is too long: 214000 tokens > 200000 maximum",
        llm_provider="anthropic",
        model="claude-sonnet-5",
    )


def model_not_found() -> Exception:
    """A 404 from OpenAI: no such model for this account."""
    return litellm_exceptions.NotFoundError(
        message="OpenAIException - The model `gpt-9` does not exist or you do not have access.",
        llm_provider="openai",
        model="gpt-9",
    )
