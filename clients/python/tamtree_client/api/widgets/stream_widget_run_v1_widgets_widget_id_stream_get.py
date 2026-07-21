from http import HTTPStatus
from typing import Any, Optional, Union, cast

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.http_validation_error import HTTPValidationError
from ...types import Response


def _get_kwargs(
    widget_id: str,
) -> dict[str, Any]:
    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": f"/v1/widgets/{widget_id}/stream",
    }

    return _kwargs


def _parse_response(
    *, client: Union[AuthenticatedClient, Client], response: httpx.Response
) -> Optional[Union[Any, HTTPValidationError]]:
    if response.status_code == 200:
        response_200 = cast(Any, None)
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
) -> Response[Union[Any, HTTPValidationError]]:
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
) -> Response[Union[Any, HTTPValidationError]]:
    """Stream Widget Run

     §6.10 run lifecycle SSE for the widget. The token arrives via `?token=`
    (`EventSource` cannot set headers). When the browser sends `Origin` it is
    re-validated against the token claim; same-origin EventSource often omits
    it, in which case the signed claim is checked against the allowlist
    instead (SEC-E4). `?run_id=` selects the run; `Last-Event-ID`/`?after=`
    replays; `?tokens=false` drops live deltas.

    Args:
        widget_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[Any, HTTPValidationError]]
    """

    kwargs = _get_kwargs(
        widget_id=widget_id,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    widget_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
) -> Optional[Union[Any, HTTPValidationError]]:
    """Stream Widget Run

     §6.10 run lifecycle SSE for the widget. The token arrives via `?token=`
    (`EventSource` cannot set headers). When the browser sends `Origin` it is
    re-validated against the token claim; same-origin EventSource often omits
    it, in which case the signed claim is checked against the allowlist
    instead (SEC-E4). `?run_id=` selects the run; `Last-Event-ID`/`?after=`
    replays; `?tokens=false` drops live deltas.

    Args:
        widget_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[Any, HTTPValidationError]
    """

    return sync_detailed(
        widget_id=widget_id,
        client=client,
    ).parsed


async def asyncio_detailed(
    widget_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
) -> Response[Union[Any, HTTPValidationError]]:
    """Stream Widget Run

     §6.10 run lifecycle SSE for the widget. The token arrives via `?token=`
    (`EventSource` cannot set headers). When the browser sends `Origin` it is
    re-validated against the token claim; same-origin EventSource often omits
    it, in which case the signed claim is checked against the allowlist
    instead (SEC-E4). `?run_id=` selects the run; `Last-Event-ID`/`?after=`
    replays; `?tokens=false` drops live deltas.

    Args:
        widget_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[Any, HTTPValidationError]]
    """

    kwargs = _get_kwargs(
        widget_id=widget_id,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    widget_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
) -> Optional[Union[Any, HTTPValidationError]]:
    """Stream Widget Run

     §6.10 run lifecycle SSE for the widget. The token arrives via `?token=`
    (`EventSource` cannot set headers). When the browser sends `Origin` it is
    re-validated against the token claim; same-origin EventSource often omits
    it, in which case the signed claim is checked against the allowlist
    instead (SEC-E4). `?run_id=` selects the run; `Last-Event-ID`/`?after=`
    replays; `?tokens=false` drops live deltas.

    Args:
        widget_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[Any, HTTPValidationError]
    """

    return (
        await asyncio_detailed(
            widget_id=widget_id,
            client=client,
        )
    ).parsed
