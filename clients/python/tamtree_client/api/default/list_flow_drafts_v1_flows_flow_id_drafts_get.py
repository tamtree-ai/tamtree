from http import HTTPStatus
from typing import Any, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.draft_revision_page import DraftRevisionPage
from ...models.http_validation_error import HTTPValidationError
from ...types import UNSET, Response, Unset


def _get_kwargs(
    flow_id: str,
    *,
    limit: Union[Unset, int] = 20,
    cursor: Union[None, Unset, str] = UNSET,
) -> dict[str, Any]:
    params: dict[str, Any] = {}

    params["limit"] = limit

    json_cursor: Union[None, Unset, str]
    if isinstance(cursor, Unset):
        json_cursor = UNSET
    else:
        json_cursor = cursor
    params["cursor"] = json_cursor

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": f"/v1/flows/{flow_id}/drafts",
        "params": params,
    }

    return _kwargs


def _parse_response(
    *, client: Union[AuthenticatedClient, Client], response: httpx.Response
) -> Optional[Union[DraftRevisionPage, HTTPValidationError]]:
    if response.status_code == 200:
        response_200 = DraftRevisionPage.from_dict(response.json())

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
) -> Response[Union[DraftRevisionPage, HTTPValidationError]]:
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
    limit: Union[Unset, int] = 20,
    cursor: Union[None, Unset, str] = UNSET,
) -> Response[Union[DraftRevisionPage, HTTPValidationError]]:
    """List Flow Drafts

     The draft's checkpoints, newest first (ADR 0016 Draft history).

    Args:
        flow_id (str):
        limit (Union[Unset, int]):  Default: 20.
        cursor (Union[None, Unset, str]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[DraftRevisionPage, HTTPValidationError]]
    """

    kwargs = _get_kwargs(
        flow_id=flow_id,
        limit=limit,
        cursor=cursor,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    flow_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
    limit: Union[Unset, int] = 20,
    cursor: Union[None, Unset, str] = UNSET,
) -> Optional[Union[DraftRevisionPage, HTTPValidationError]]:
    """List Flow Drafts

     The draft's checkpoints, newest first (ADR 0016 Draft history).

    Args:
        flow_id (str):
        limit (Union[Unset, int]):  Default: 20.
        cursor (Union[None, Unset, str]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[DraftRevisionPage, HTTPValidationError]
    """

    return sync_detailed(
        flow_id=flow_id,
        client=client,
        limit=limit,
        cursor=cursor,
    ).parsed


async def asyncio_detailed(
    flow_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
    limit: Union[Unset, int] = 20,
    cursor: Union[None, Unset, str] = UNSET,
) -> Response[Union[DraftRevisionPage, HTTPValidationError]]:
    """List Flow Drafts

     The draft's checkpoints, newest first (ADR 0016 Draft history).

    Args:
        flow_id (str):
        limit (Union[Unset, int]):  Default: 20.
        cursor (Union[None, Unset, str]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[DraftRevisionPage, HTTPValidationError]]
    """

    kwargs = _get_kwargs(
        flow_id=flow_id,
        limit=limit,
        cursor=cursor,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    flow_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
    limit: Union[Unset, int] = 20,
    cursor: Union[None, Unset, str] = UNSET,
) -> Optional[Union[DraftRevisionPage, HTTPValidationError]]:
    """List Flow Drafts

     The draft's checkpoints, newest first (ADR 0016 Draft history).

    Args:
        flow_id (str):
        limit (Union[Unset, int]):  Default: 20.
        cursor (Union[None, Unset, str]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[DraftRevisionPage, HTTPValidationError]
    """

    return (
        await asyncio_detailed(
            flow_id=flow_id,
            client=client,
            limit=limit,
            cursor=cursor,
        )
    ).parsed
