from http import HTTPStatus
from typing import Any, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.flow_out import FlowOut
from ...models.flow_update import FlowUpdate
from ...models.http_validation_error import HTTPValidationError
from ...types import Response


def _get_kwargs(
    flow_id: str,
    *,
    body: FlowUpdate,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "put",
        "url": f"/v1/flows/{flow_id}",
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: Union[AuthenticatedClient, Client], response: httpx.Response
) -> Optional[Union[FlowOut, HTTPValidationError]]:
    if response.status_code == 200:
        response_200 = FlowOut.from_dict(response.json())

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
) -> Response[Union[FlowOut, HTTPValidationError]]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    flow_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
    body: FlowUpdate,
) -> Response[Union[FlowOut, HTTPValidationError]]:
    """Update Flow

     Save the flow's name and/or **draft** definition. P9.1 §WS1 semantics:
    a definition change no longer publishes — runs keep executing the active
    published version until `POST /flows/{id}/publish` promotes the draft
    through the gate.

    Args:
        flow_id (str):
        body (FlowUpdate):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[FlowOut, HTTPValidationError]]
    """

    kwargs = _get_kwargs(
        flow_id=flow_id,
        body=body,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    flow_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
    body: FlowUpdate,
) -> Optional[Union[FlowOut, HTTPValidationError]]:
    """Update Flow

     Save the flow's name and/or **draft** definition. P9.1 §WS1 semantics:
    a definition change no longer publishes — runs keep executing the active
    published version until `POST /flows/{id}/publish` promotes the draft
    through the gate.

    Args:
        flow_id (str):
        body (FlowUpdate):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[FlowOut, HTTPValidationError]
    """

    return sync_detailed(
        flow_id=flow_id,
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    flow_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
    body: FlowUpdate,
) -> Response[Union[FlowOut, HTTPValidationError]]:
    """Update Flow

     Save the flow's name and/or **draft** definition. P9.1 §WS1 semantics:
    a definition change no longer publishes — runs keep executing the active
    published version until `POST /flows/{id}/publish` promotes the draft
    through the gate.

    Args:
        flow_id (str):
        body (FlowUpdate):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[FlowOut, HTTPValidationError]]
    """

    kwargs = _get_kwargs(
        flow_id=flow_id,
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    flow_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
    body: FlowUpdate,
) -> Optional[Union[FlowOut, HTTPValidationError]]:
    """Update Flow

     Save the flow's name and/or **draft** definition. P9.1 §WS1 semantics:
    a definition change no longer publishes — runs keep executing the active
    published version until `POST /flows/{id}/publish` promotes the draft
    through the gate.

    Args:
        flow_id (str):
        body (FlowUpdate):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[FlowOut, HTTPValidationError]
    """

    return (
        await asyncio_detailed(
            flow_id=flow_id,
            client=client,
            body=body,
        )
    ).parsed
