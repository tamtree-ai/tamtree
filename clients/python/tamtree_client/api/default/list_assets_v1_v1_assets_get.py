from http import HTTPStatus
from typing import Any, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.asset_meta_page import AssetMetaPage
from ...models.http_validation_error import HTTPValidationError
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    tag: Union[None, Unset, list[str]] = UNSET,
    kind: Union[None, Unset, str] = UNSET,
    q: Union[None, Unset, str] = UNSET,
    limit: Union[Unset, int] = 50,
) -> dict[str, Any]:
    params: dict[str, Any] = {}

    json_tag: Union[None, Unset, list[str]]
    if isinstance(tag, Unset):
        json_tag = UNSET
    elif isinstance(tag, list):
        json_tag = tag

    else:
        json_tag = tag
    params["tag"] = json_tag

    json_kind: Union[None, Unset, str]
    if isinstance(kind, Unset):
        json_kind = UNSET
    else:
        json_kind = kind
    params["kind"] = json_kind

    json_q: Union[None, Unset, str]
    if isinstance(q, Unset):
        json_q = UNSET
    else:
        json_q = q
    params["q"] = json_q

    params["limit"] = limit

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/v1/assets",
        "params": params,
    }

    return _kwargs


def _parse_response(
    *, client: Union[AuthenticatedClient, Client], response: httpx.Response
) -> Optional[Union[AssetMetaPage, HTTPValidationError]]:
    if response.status_code == 200:
        response_200 = AssetMetaPage.from_dict(response.json())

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
) -> Response[Union[AssetMetaPage, HTTPValidationError]]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: Union[AuthenticatedClient, Client],
    tag: Union[None, Unset, list[str]] = UNSET,
    kind: Union[None, Unset, str] = UNSET,
    q: Union[None, Unset, str] = UNSET,
    limit: Union[Unset, int] = 50,
) -> Response[Union[AssetMetaPage, HTTPValidationError]]:
    """List Assets V1

    Args:
        tag (Union[None, Unset, list[str]]):
        kind (Union[None, Unset, str]):
        q (Union[None, Unset, str]):
        limit (Union[Unset, int]):  Default: 50.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[AssetMetaPage, HTTPValidationError]]
    """

    kwargs = _get_kwargs(
        tag=tag,
        kind=kind,
        q=q,
        limit=limit,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: Union[AuthenticatedClient, Client],
    tag: Union[None, Unset, list[str]] = UNSET,
    kind: Union[None, Unset, str] = UNSET,
    q: Union[None, Unset, str] = UNSET,
    limit: Union[Unset, int] = 50,
) -> Optional[Union[AssetMetaPage, HTTPValidationError]]:
    """List Assets V1

    Args:
        tag (Union[None, Unset, list[str]]):
        kind (Union[None, Unset, str]):
        q (Union[None, Unset, str]):
        limit (Union[Unset, int]):  Default: 50.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[AssetMetaPage, HTTPValidationError]
    """

    return sync_detailed(
        client=client,
        tag=tag,
        kind=kind,
        q=q,
        limit=limit,
    ).parsed


async def asyncio_detailed(
    *,
    client: Union[AuthenticatedClient, Client],
    tag: Union[None, Unset, list[str]] = UNSET,
    kind: Union[None, Unset, str] = UNSET,
    q: Union[None, Unset, str] = UNSET,
    limit: Union[Unset, int] = 50,
) -> Response[Union[AssetMetaPage, HTTPValidationError]]:
    """List Assets V1

    Args:
        tag (Union[None, Unset, list[str]]):
        kind (Union[None, Unset, str]):
        q (Union[None, Unset, str]):
        limit (Union[Unset, int]):  Default: 50.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[AssetMetaPage, HTTPValidationError]]
    """

    kwargs = _get_kwargs(
        tag=tag,
        kind=kind,
        q=q,
        limit=limit,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: Union[AuthenticatedClient, Client],
    tag: Union[None, Unset, list[str]] = UNSET,
    kind: Union[None, Unset, str] = UNSET,
    q: Union[None, Unset, str] = UNSET,
    limit: Union[Unset, int] = 50,
) -> Optional[Union[AssetMetaPage, HTTPValidationError]]:
    """List Assets V1

    Args:
        tag (Union[None, Unset, list[str]]):
        kind (Union[None, Unset, str]):
        q (Union[None, Unset, str]):
        limit (Union[Unset, int]):  Default: 50.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[AssetMetaPage, HTTPValidationError]
    """

    return (
        await asyncio_detailed(
            client=client,
            tag=tag,
            kind=kind,
            q=q,
            limit=limit,
        )
    ).parsed
