"""`SearchProvider` — the web search behind the built-in `web_search` tool
(crew-essentials CE6, contracts 2.12.0).

Tavily is the first-party provider (D1). A self-hoster brings another (Brave,
SearXNG, an internal index) by registering one under `tamtree.search_providers`.

The provider is handed what it needs and nothing more: the egress-policed HTTP
client (so the scheme allowlist, private-range denial and redirect checks apply
to its calls too) and the decrypted fields of the workspace credential whose
type it declares. It never reads settings, the database or the run.
"""

from collections.abc import Mapping
from typing import ClassVar, Protocol, runtime_checkable

from pydantic import BaseModel

from tamtree_plugin_sdk.http_client import SafeHttpClient

__all__ = ["SearchProvider", "SearchProviderError", "SearchResult"]


class SearchResult(BaseModel):
    """One hit, in the shape the model is shown."""

    title: str
    url: str
    snippet: str = ""


class SearchProviderError(Exception):
    """The provider could not answer; the message is shown to the model, so it
    says what went wrong in a sentence (a rejected key, a quota, an outage)."""


@runtime_checkable
class SearchProvider(Protocol):
    """Answers a web search. Registered under `tamtree.search_providers`.

    Contract: returns at most `k` results, best first, each with an absolute
    `http(s)` URL. Raises `SearchProviderError` rather than returning an empty
    list when the search itself failed, so "no results" and "search is broken"
    read differently to the model.

    `credential_type` names the workspace credential type the provider reads
    (`"tavily"`); web search counts as set up in a workspace that holds a
    credential of that type.
    """

    name: ClassVar[str]
    display_name: ClassVar[str]
    credential_type: ClassVar[str]

    async def search(
        self,
        query: str,
        k: int,
        *,
        credential: Mapping[str, str],
        http: SafeHttpClient,
    ) -> list[SearchResult]: ...
