from http import HTTPStatus
from typing import Any, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.http_validation_error import HTTPValidationError
from ...models.model_page_out import ModelPageOut
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    modality: Union[None, Unset, str] = UNSET,
) -> dict[str, Any]:
    params: dict[str, Any] = {}

    json_modality: Union[None, Unset, str]
    if isinstance(modality, Unset):
        json_modality = UNSET
    else:
        json_modality = modality
    params["modality"] = json_modality

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/v1/models",
        "params": params,
    }

    return _kwargs


def _parse_response(
    *, client: Union[AuthenticatedClient, Client], response: httpx.Response
) -> Optional[Union[HTTPValidationError, ModelPageOut]]:
    if response.status_code == 200:
        response_200 = ModelPageOut.from_dict(response.json())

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
) -> Response[Union[HTTPValidationError, ModelPageOut]]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: Union[AuthenticatedClient, Client],
    modality: Union[None, Unset, str] = UNSET,
) -> Response[Union[HTTPValidationError, ModelPageOut]]:
    """List Models V1

     The workspace's model profiles (provider, model, default flag). A
    profile's key is reported only as `has_credential`.

    Args:
        modality (Union[None, Unset, str]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[HTTPValidationError, ModelPageOut]]
    """

    kwargs = _get_kwargs(
        modality=modality,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: Union[AuthenticatedClient, Client],
    modality: Union[None, Unset, str] = UNSET,
) -> Optional[Union[HTTPValidationError, ModelPageOut]]:
    """List Models V1

     The workspace's model profiles (provider, model, default flag). A
    profile's key is reported only as `has_credential`.

    Args:
        modality (Union[None, Unset, str]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[HTTPValidationError, ModelPageOut]
    """

    return sync_detailed(
        client=client,
        modality=modality,
    ).parsed


async def asyncio_detailed(
    *,
    client: Union[AuthenticatedClient, Client],
    modality: Union[None, Unset, str] = UNSET,
) -> Response[Union[HTTPValidationError, ModelPageOut]]:
    """List Models V1

     The workspace's model profiles (provider, model, default flag). A
    profile's key is reported only as `has_credential`.

    Args:
        modality (Union[None, Unset, str]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[HTTPValidationError, ModelPageOut]]
    """

    kwargs = _get_kwargs(
        modality=modality,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: Union[AuthenticatedClient, Client],
    modality: Union[None, Unset, str] = UNSET,
) -> Optional[Union[HTTPValidationError, ModelPageOut]]:
    """List Models V1

     The workspace's model profiles (provider, model, default flag). A
    profile's key is reported only as `has_credential`.

    Args:
        modality (Union[None, Unset, str]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[HTTPValidationError, ModelPageOut]
    """

    return (
        await asyncio_detailed(
            client=client,
            modality=modality,
        )
    ).parsed
