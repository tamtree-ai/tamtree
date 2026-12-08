from http import HTTPStatus
from typing import Any, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.http_validation_error import HTTPValidationError
from ...models.plugin_enabled_in import PluginEnabledIn
from ...models.plugin_state_out import PluginStateOut
from ...types import Response


def _get_kwargs(
    plugin_name: str,
    *,
    body: PluginEnabledIn,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "patch",
        "url": f"/v1/plugins/{plugin_name}",
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: Union[AuthenticatedClient, Client], response: httpx.Response
) -> Optional[Union[HTTPValidationError, PluginStateOut]]:
    if response.status_code == 200:
        response_200 = PluginStateOut.from_dict(response.json())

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
) -> Response[Union[HTTPValidationError, PluginStateOut]]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    plugin_name: str,
    *,
    client: Union[AuthenticatedClient, Client],
    body: PluginEnabledIn,
) -> Response[Union[HTTPValidationError, PluginStateOut]]:
    """Set Plugin Enabled V1

    Args:
        plugin_name (str):
        body (PluginEnabledIn):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[HTTPValidationError, PluginStateOut]]
    """

    kwargs = _get_kwargs(
        plugin_name=plugin_name,
        body=body,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    plugin_name: str,
    *,
    client: Union[AuthenticatedClient, Client],
    body: PluginEnabledIn,
) -> Optional[Union[HTTPValidationError, PluginStateOut]]:
    """Set Plugin Enabled V1

    Args:
        plugin_name (str):
        body (PluginEnabledIn):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[HTTPValidationError, PluginStateOut]
    """

    return sync_detailed(
        plugin_name=plugin_name,
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    plugin_name: str,
    *,
    client: Union[AuthenticatedClient, Client],
    body: PluginEnabledIn,
) -> Response[Union[HTTPValidationError, PluginStateOut]]:
    """Set Plugin Enabled V1

    Args:
        plugin_name (str):
        body (PluginEnabledIn):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[HTTPValidationError, PluginStateOut]]
    """

    kwargs = _get_kwargs(
        plugin_name=plugin_name,
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    plugin_name: str,
    *,
    client: Union[AuthenticatedClient, Client],
    body: PluginEnabledIn,
) -> Optional[Union[HTTPValidationError, PluginStateOut]]:
    """Set Plugin Enabled V1

    Args:
        plugin_name (str):
        body (PluginEnabledIn):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[HTTPValidationError, PluginStateOut]
    """

    return (
        await asyncio_detailed(
            plugin_name=plugin_name,
            client=client,
            body=body,
        )
    ).parsed
