from http import HTTPStatus
from typing import Any, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.flow_create import FlowCreate
from ...models.flow_out import FlowOut
from ...models.http_validation_error import HTTPValidationError
from ...types import Response


def _get_kwargs(
    *,
    body: FlowCreate,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": "/v1/flows",
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: Union[AuthenticatedClient, Client], response: httpx.Response
) -> Optional[Union[FlowOut, HTTPValidationError]]:
    if response.status_code == 201:
        response_201 = FlowOut.from_dict(response.json())

        return response_201
    if response.status_code == 422:
        response_422 = HTTPValidationError.from_dict(response.json())

        return response_422
    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: Union[AuthenticatedClient, Client], response: httpx.Response
) -> Response[Union[FlowOut, HTTPValidationError]]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: Union[AuthenticatedClient, Client],
    body: FlowCreate,
) -> Response[Union[FlowOut, HTTPValidationError]]:
    """Create Flow

     Create a flow and publish version 1 through the promotion gate (P9.1
    §WS1 semantics via the shared `publishing.py` core). Ungated workspaces
    keep the historic behavior — create returns a runnable published flow;
    with gates the first version lands `pending_gate` and activates only when
    the gate passes.

    Tamtree MCP M2.2: with `publish: false` the flow is created as a draft and
    nothing goes live — all `draft:flows` may do. Publishing on create still
    needs `write:flows` (which implies `draft:flows`, so existing keys pass).

    Args:
        body (FlowCreate):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[FlowOut, HTTPValidationError]]
    """

    kwargs = _get_kwargs(
        body=body,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: Union[AuthenticatedClient, Client],
    body: FlowCreate,
) -> Optional[Union[FlowOut, HTTPValidationError]]:
    """Create Flow

     Create a flow and publish version 1 through the promotion gate (P9.1
    §WS1 semantics via the shared `publishing.py` core). Ungated workspaces
    keep the historic behavior — create returns a runnable published flow;
    with gates the first version lands `pending_gate` and activates only when
    the gate passes.

    Tamtree MCP M2.2: with `publish: false` the flow is created as a draft and
    nothing goes live — all `draft:flows` may do. Publishing on create still
    needs `write:flows` (which implies `draft:flows`, so existing keys pass).

    Args:
        body (FlowCreate):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[FlowOut, HTTPValidationError]
    """

    return sync_detailed(
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    *,
    client: Union[AuthenticatedClient, Client],
    body: FlowCreate,
) -> Response[Union[FlowOut, HTTPValidationError]]:
    """Create Flow

     Create a flow and publish version 1 through the promotion gate (P9.1
    §WS1 semantics via the shared `publishing.py` core). Ungated workspaces
    keep the historic behavior — create returns a runnable published flow;
    with gates the first version lands `pending_gate` and activates only when
    the gate passes.

    Tamtree MCP M2.2: with `publish: false` the flow is created as a draft and
    nothing goes live — all `draft:flows` may do. Publishing on create still
    needs `write:flows` (which implies `draft:flows`, so existing keys pass).

    Args:
        body (FlowCreate):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[FlowOut, HTTPValidationError]]
    """

    kwargs = _get_kwargs(
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: Union[AuthenticatedClient, Client],
    body: FlowCreate,
) -> Optional[Union[FlowOut, HTTPValidationError]]:
    """Create Flow

     Create a flow and publish version 1 through the promotion gate (P9.1
    §WS1 semantics via the shared `publishing.py` core). Ungated workspaces
    keep the historic behavior — create returns a runnable published flow;
    with gates the first version lands `pending_gate` and activates only when
    the gate passes.

    Tamtree MCP M2.2: with `publish: false` the flow is created as a draft and
    nothing goes live — all `draft:flows` may do. Publishing on create still
    needs `write:flows` (which implies `draft:flows`, so existing keys pass).

    Args:
        body (FlowCreate):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[FlowOut, HTTPValidationError]
    """

    return (
        await asyncio_detailed(
            client=client,
            body=body,
        )
    ).parsed
