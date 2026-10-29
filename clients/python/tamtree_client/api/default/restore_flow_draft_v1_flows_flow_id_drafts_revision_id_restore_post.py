from http import HTTPStatus
from typing import Any, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.flow_out import FlowOut
from ...models.http_validation_error import HTTPValidationError
from ...types import Response


def _get_kwargs(
    flow_id: str,
    revision_id: str,
) -> dict[str, Any]:
    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": f"/v1/flows/{flow_id}/drafts/{revision_id}/restore",
    }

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
    revision_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
) -> Response[Union[FlowOut, HTTPValidationError]]:
    """Restore Flow Draft

     Put a revision's whole draft back. The restore is itself a revision, so
    it can be undone; it never publishes.

    Args:
        flow_id (str):
        revision_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[FlowOut, HTTPValidationError]]
    """

    kwargs = _get_kwargs(
        flow_id=flow_id,
        revision_id=revision_id,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    flow_id: str,
    revision_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
) -> Optional[Union[FlowOut, HTTPValidationError]]:
    """Restore Flow Draft

     Put a revision's whole draft back. The restore is itself a revision, so
    it can be undone; it never publishes.

    Args:
        flow_id (str):
        revision_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[FlowOut, HTTPValidationError]
    """

    return sync_detailed(
        flow_id=flow_id,
        revision_id=revision_id,
        client=client,
    ).parsed


async def asyncio_detailed(
    flow_id: str,
    revision_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
) -> Response[Union[FlowOut, HTTPValidationError]]:
    """Restore Flow Draft

     Put a revision's whole draft back. The restore is itself a revision, so
    it can be undone; it never publishes.

    Args:
        flow_id (str):
        revision_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[FlowOut, HTTPValidationError]]
    """

    kwargs = _get_kwargs(
        flow_id=flow_id,
        revision_id=revision_id,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    flow_id: str,
    revision_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
) -> Optional[Union[FlowOut, HTTPValidationError]]:
    """Restore Flow Draft

     Put a revision's whole draft back. The restore is itself a revision, so
    it can be undone; it never publishes.

    Args:
        flow_id (str):
        revision_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[FlowOut, HTTPValidationError]
    """

    return (
        await asyncio_detailed(
            flow_id=flow_id,
            revision_id=revision_id,
            client=client,
        )
    ).parsed
