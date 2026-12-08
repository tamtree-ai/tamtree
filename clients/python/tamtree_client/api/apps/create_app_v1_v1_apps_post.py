from http import HTTPStatus
from typing import Any, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.app_in import AppIn
from ...models.app_out import AppOut
from ...models.http_validation_error import HTTPValidationError
from ...types import Response


def _get_kwargs(
    *,
    body: AppIn,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": "/v1/apps",
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: Union[AuthenticatedClient, Client], response: httpx.Response
) -> Optional[Union[AppOut, HTTPValidationError]]:
    if response.status_code == 201:
        response_201 = AppOut.from_dict(response.json())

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
) -> Response[Union[AppOut, HTTPValidationError]]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: Union[AuthenticatedClient, Client],
    body: AppIn,
) -> Response[Union[AppOut, HTTPValidationError]]:
    """Create App V1

     Register a deployable unit. See `create_app`.

    `admin`, not `publish:app`: a key that may publish into an App it was issued
    for should not be able to create a second one, because the workspace's
    decision to run a new deployable unit is exactly what the App record is.

    Args:
        body (AppIn):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[AppOut, HTTPValidationError]]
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
    body: AppIn,
) -> Optional[Union[AppOut, HTTPValidationError]]:
    """Create App V1

     Register a deployable unit. See `create_app`.

    `admin`, not `publish:app`: a key that may publish into an App it was issued
    for should not be able to create a second one, because the workspace's
    decision to run a new deployable unit is exactly what the App record is.

    Args:
        body (AppIn):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[AppOut, HTTPValidationError]
    """

    return sync_detailed(
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    *,
    client: Union[AuthenticatedClient, Client],
    body: AppIn,
) -> Response[Union[AppOut, HTTPValidationError]]:
    """Create App V1

     Register a deployable unit. See `create_app`.

    `admin`, not `publish:app`: a key that may publish into an App it was issued
    for should not be able to create a second one, because the workspace's
    decision to run a new deployable unit is exactly what the App record is.

    Args:
        body (AppIn):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[AppOut, HTTPValidationError]]
    """

    kwargs = _get_kwargs(
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: Union[AuthenticatedClient, Client],
    body: AppIn,
) -> Optional[Union[AppOut, HTTPValidationError]]:
    """Create App V1

     Register a deployable unit. See `create_app`.

    `admin`, not `publish:app`: a key that may publish into an App it was issued
    for should not be able to create a second one, because the workspace's
    decision to run a new deployable unit is exactly what the App record is.

    Args:
        body (AppIn):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[AppOut, HTTPValidationError]
    """

    return (
        await asyncio_detailed(
            client=client,
            body=body,
        )
    ).parsed
