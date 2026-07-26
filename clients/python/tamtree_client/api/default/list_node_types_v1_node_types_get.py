from http import HTTPStatus
from typing import Any, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.node_types_out import NodeTypesOut
from ...types import Response


def _get_kwargs() -> dict[str, Any]:
    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/v1/node-types",
    }

    return _kwargs


def _parse_response(*, client: Union[AuthenticatedClient, Client], response: httpx.Response) -> Optional[NodeTypesOut]:
    if response.status_code == 200:
        response_200 = NodeTypesOut.from_dict(response.json())

        return response_200
    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(*, client: Union[AuthenticatedClient, Client], response: httpx.Response) -> Response[NodeTypesOut]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: Union[AuthenticatedClient, Client],
) -> Response[NodeTypesOut]:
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

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[NodeTypesOut]
    """

    kwargs = _get_kwargs()

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: Union[AuthenticatedClient, Client],
) -> Optional[NodeTypesOut]:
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

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        NodeTypesOut
    """

    return sync_detailed(
        client=client,
    ).parsed


async def asyncio_detailed(
    *,
    client: Union[AuthenticatedClient, Client],
) -> Response[NodeTypesOut]:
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

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[NodeTypesOut]
    """

    kwargs = _get_kwargs()

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: Union[AuthenticatedClient, Client],
) -> Optional[NodeTypesOut]:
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

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        NodeTypesOut
    """

    return (
        await asyncio_detailed(
            client=client,
        )
    ).parsed
