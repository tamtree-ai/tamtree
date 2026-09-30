from http import HTTPStatus
from typing import Any, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.http_validation_error import HTTPValidationError
from ...models.stream_ticket_in import StreamTicketIn
from ...models.stream_ticket_out import StreamTicketOut
from ...types import Response


def _get_kwargs(
    widget_id: str,
    *,
    body: StreamTicketIn,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": f"/v1/widgets/{widget_id}/stream-ticket",
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: Union[AuthenticatedClient, Client], response: httpx.Response
) -> Optional[Union[HTTPValidationError, StreamTicketOut]]:
    if response.status_code == 201:
        response_201 = StreamTicketOut.from_dict(response.json())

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
) -> Response[Union[HTTPValidationError, StreamTicketOut]]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    widget_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
    body: StreamTicketIn,
) -> Response[Union[HTTPValidationError, StreamTicketOut]]:
    """Mint Widget Stream Ticket

     L4: trade the `vt_` bearer (a header, so never logged) for a one-use,
    60-second ticket to open one run's stream. Checks exactly what the stream
    route checks, so a ticket is never minted for a run the visitor can't read.

    Args:
        widget_id (str):
        body (StreamTicketIn):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[HTTPValidationError, StreamTicketOut]]
    """

    kwargs = _get_kwargs(
        widget_id=widget_id,
        body=body,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    widget_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
    body: StreamTicketIn,
) -> Optional[Union[HTTPValidationError, StreamTicketOut]]:
    """Mint Widget Stream Ticket

     L4: trade the `vt_` bearer (a header, so never logged) for a one-use,
    60-second ticket to open one run's stream. Checks exactly what the stream
    route checks, so a ticket is never minted for a run the visitor can't read.

    Args:
        widget_id (str):
        body (StreamTicketIn):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[HTTPValidationError, StreamTicketOut]
    """

    return sync_detailed(
        widget_id=widget_id,
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    widget_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
    body: StreamTicketIn,
) -> Response[Union[HTTPValidationError, StreamTicketOut]]:
    """Mint Widget Stream Ticket

     L4: trade the `vt_` bearer (a header, so never logged) for a one-use,
    60-second ticket to open one run's stream. Checks exactly what the stream
    route checks, so a ticket is never minted for a run the visitor can't read.

    Args:
        widget_id (str):
        body (StreamTicketIn):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[HTTPValidationError, StreamTicketOut]]
    """

    kwargs = _get_kwargs(
        widget_id=widget_id,
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    widget_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
    body: StreamTicketIn,
) -> Optional[Union[HTTPValidationError, StreamTicketOut]]:
    """Mint Widget Stream Ticket

     L4: trade the `vt_` bearer (a header, so never logged) for a one-use,
    60-second ticket to open one run's stream. Checks exactly what the stream
    route checks, so a ticket is never minted for a run the visitor can't read.

    Args:
        widget_id (str):
        body (StreamTicketIn):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[HTTPValidationError, StreamTicketOut]
    """

    return (
        await asyncio_detailed(
            widget_id=widget_id,
            client=client,
            body=body,
        )
    ).parsed
