from http import HTTPStatus
from typing import Any, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.http_validation_error import HTTPValidationError
from ...models.node_types_out import NodeTypesOut
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    q: Union[None, Unset, str] = UNSET,
) -> dict[str, Any]:
    params: dict[str, Any] = {}

    json_q: Union[None, Unset, str]
    if isinstance(q, Unset):
        json_q = UNSET
    else:
        json_q = q
    params["q"] = json_q

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/v1/node-types",
        "params": params,
    }

    return _kwargs


def _parse_response(
    *, client: Union[AuthenticatedClient, Client], response: httpx.Response
) -> Optional[Union[HTTPValidationError, NodeTypesOut]]:
    if response.status_code == 200:
        response_200 = NodeTypesOut.from_dict(response.json())

        return response_200
    if response.status_code == 422:
        response_422 = HTTPValidationError.from_dict(response.json())

        return response_422
    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: Union[AuthenticatedClient, Client], response: httpx.Response
) -> Response[Union[HTTPValidationError, NodeTypesOut]]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: Union[AuthenticatedClient, Client],
    q: Union[None, Unset, str] = UNSET,
) -> Response[Union[HTTPValidationError, NodeTypesOut]]:
    r"""List Node Types

     The target's node registry for target-pinned validation (DP-B/B5): every
    registered node type and its current manifest `version`, minus any plugin
    this workspace has disabled (a pin on a disabled node would fail at run, so
    validate must see it as absent). `tamtree validate --against <url>` reads
    this to check a compiled flow's `type_version` pins + `apiVersion` before a
    push, without a studio round-trip.

    Workspace-scoped since H6, because half the catalog now is: a declarative
    node is a row in the workspace's own `declarative_extensions`, and a flow
    validated against a target has to see it or every pin on one reads as \"not
    installed on the target\". Another tenant's nodes are invisible here.

    Tamtree MCP M2.1: `?q=` keeps the types whose name, display name, category
    or description contains every word of it (case-insensitive), and each item
    carries a one-line summary — the catalog search an agent starts from.

    Args:
        q (Union[None, Unset, str]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[HTTPValidationError, NodeTypesOut]]
    """

    kwargs = _get_kwargs(
        q=q,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: Union[AuthenticatedClient, Client],
    q: Union[None, Unset, str] = UNSET,
) -> Optional[Union[HTTPValidationError, NodeTypesOut]]:
    r"""List Node Types

     The target's node registry for target-pinned validation (DP-B/B5): every
    registered node type and its current manifest `version`, minus any plugin
    this workspace has disabled (a pin on a disabled node would fail at run, so
    validate must see it as absent). `tamtree validate --against <url>` reads
    this to check a compiled flow's `type_version` pins + `apiVersion` before a
    push, without a studio round-trip.

    Workspace-scoped since H6, because half the catalog now is: a declarative
    node is a row in the workspace's own `declarative_extensions`, and a flow
    validated against a target has to see it or every pin on one reads as \"not
    installed on the target\". Another tenant's nodes are invisible here.

    Tamtree MCP M2.1: `?q=` keeps the types whose name, display name, category
    or description contains every word of it (case-insensitive), and each item
    carries a one-line summary — the catalog search an agent starts from.

    Args:
        q (Union[None, Unset, str]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[HTTPValidationError, NodeTypesOut]
    """

    return sync_detailed(
        client=client,
        q=q,
    ).parsed


async def asyncio_detailed(
    *,
    client: Union[AuthenticatedClient, Client],
    q: Union[None, Unset, str] = UNSET,
) -> Response[Union[HTTPValidationError, NodeTypesOut]]:
    r"""List Node Types

     The target's node registry for target-pinned validation (DP-B/B5): every
    registered node type and its current manifest `version`, minus any plugin
    this workspace has disabled (a pin on a disabled node would fail at run, so
    validate must see it as absent). `tamtree validate --against <url>` reads
    this to check a compiled flow's `type_version` pins + `apiVersion` before a
    push, without a studio round-trip.

    Workspace-scoped since H6, because half the catalog now is: a declarative
    node is a row in the workspace's own `declarative_extensions`, and a flow
    validated against a target has to see it or every pin on one reads as \"not
    installed on the target\". Another tenant's nodes are invisible here.

    Tamtree MCP M2.1: `?q=` keeps the types whose name, display name, category
    or description contains every word of it (case-insensitive), and each item
    carries a one-line summary — the catalog search an agent starts from.

    Args:
        q (Union[None, Unset, str]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[HTTPValidationError, NodeTypesOut]]
    """

    kwargs = _get_kwargs(
        q=q,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: Union[AuthenticatedClient, Client],
    q: Union[None, Unset, str] = UNSET,
) -> Optional[Union[HTTPValidationError, NodeTypesOut]]:
    r"""List Node Types

     The target's node registry for target-pinned validation (DP-B/B5): every
    registered node type and its current manifest `version`, minus any plugin
    this workspace has disabled (a pin on a disabled node would fail at run, so
    validate must see it as absent). `tamtree validate --against <url>` reads
    this to check a compiled flow's `type_version` pins + `apiVersion` before a
    push, without a studio round-trip.

    Workspace-scoped since H6, because half the catalog now is: a declarative
    node is a row in the workspace's own `declarative_extensions`, and a flow
    validated against a target has to see it or every pin on one reads as \"not
    installed on the target\". Another tenant's nodes are invisible here.

    Tamtree MCP M2.1: `?q=` keeps the types whose name, display name, category
    or description contains every word of it (case-insensitive), and each item
    carries a one-line summary — the catalog search an agent starts from.

    Args:
        q (Union[None, Unset, str]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[HTTPValidationError, NodeTypesOut]
    """

    return (
        await asyncio_detailed(
            client=client,
            q=q,
        )
    ).parsed
