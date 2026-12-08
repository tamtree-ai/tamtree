from http import HTTPStatus
from typing import Any, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.api_key_self_out import ApiKeySelfOut
from ...types import Response


def _get_kwargs() -> dict[str, Any]:
    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/v1/me",
    }

    return _kwargs


def _parse_response(*, client: Union[AuthenticatedClient, Client], response: httpx.Response) -> Optional[ApiKeySelfOut]:
    if response.status_code == 200:
        response_200 = ApiKeySelfOut.from_dict(response.json())

        return response_200
    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(*, client: Union[AuthenticatedClient, Client], response: httpx.Response) -> Response[ApiKeySelfOut]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: Union[AuthenticatedClient, Client],
) -> Response[ApiKeySelfOut]:
    """Read Me

     The calling key: its workspace, identity, expiry and what it may do.

    Any key may call it, whatever its scopes, so it declares none (exempt in
    the scope-collection test): a key can always read itself. A client uses it
    to show or skip what the key cannot do; `/v1/mcp` filters `tools/list`
    with it.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[ApiKeySelfOut]
    """

    kwargs = _get_kwargs()

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: Union[AuthenticatedClient, Client],
) -> Optional[ApiKeySelfOut]:
    """Read Me

     The calling key: its workspace, identity, expiry and what it may do.

    Any key may call it, whatever its scopes, so it declares none (exempt in
    the scope-collection test): a key can always read itself. A client uses it
    to show or skip what the key cannot do; `/v1/mcp` filters `tools/list`
    with it.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        ApiKeySelfOut
    """

    return sync_detailed(
        client=client,
    ).parsed


async def asyncio_detailed(
    *,
    client: Union[AuthenticatedClient, Client],
) -> Response[ApiKeySelfOut]:
    """Read Me

     The calling key: its workspace, identity, expiry and what it may do.

    Any key may call it, whatever its scopes, so it declares none (exempt in
    the scope-collection test): a key can always read itself. A client uses it
    to show or skip what the key cannot do; `/v1/mcp` filters `tools/list`
    with it.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[ApiKeySelfOut]
    """

    kwargs = _get_kwargs()

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: Union[AuthenticatedClient, Client],
) -> Optional[ApiKeySelfOut]:
    """Read Me

     The calling key: its workspace, identity, expiry and what it may do.

    Any key may call it, whatever its scopes, so it declares none (exempt in
    the scope-collection test): a key can always read itself. A client uses it
    to show or skip what the key cannot do; `/v1/mcp` filters `tools/list`
    with it.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        ApiKeySelfOut
    """

    return (
        await asyncio_detailed(
            client=client,
        )
    ).parsed
