from http import HTTPStatus
from typing import Any, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.attachment_ref import AttachmentRef
from ...models.http_validation_error import HTTPValidationError
from ...types import Response


def _get_kwargs(
    widget_id: str,
) -> dict[str, Any]:
    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": f"/v1/widgets/{widget_id}/upload",
    }

    return _kwargs


def _parse_response(
    *, client: Union[AuthenticatedClient, Client], response: httpx.Response
) -> Optional[Union[AttachmentRef, HTTPValidationError]]:
    if response.status_code == 201:
        response_201 = AttachmentRef.from_dict(response.json())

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
) -> Response[Union[AttachmentRef, HTTPValidationError]]:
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
) -> Response[Union[AttachmentRef, HTTPValidationError]]:
    """Upload Widget File

     P8.7 (WS6): store one chat upload and return its ref. The file rides the
    raw request body (`Content-Type` is its type, `X-Filename` its name); the
    widget lists the returned ref on its next `POST .../message`. Strict
    untrusted-channel handling (§6.8): origin + visitor-token re-check and the
    per-visitor rate limit, then a content-type allowlist (415), a hard size
    cap (413), and a secret-scan of text uploads (422) — all before a byte is
    stored.

    Args:
        widget_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[AttachmentRef, HTTPValidationError]]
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
) -> Optional[Union[AttachmentRef, HTTPValidationError]]:
    """Upload Widget File

     P8.7 (WS6): store one chat upload and return its ref. The file rides the
    raw request body (`Content-Type` is its type, `X-Filename` its name); the
    widget lists the returned ref on its next `POST .../message`. Strict
    untrusted-channel handling (§6.8): origin + visitor-token re-check and the
    per-visitor rate limit, then a content-type allowlist (415), a hard size
    cap (413), and a secret-scan of text uploads (422) — all before a byte is
    stored.

    Args:
        widget_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[AttachmentRef, HTTPValidationError]
    """

    return sync_detailed(
        widget_id=widget_id,
        client=client,
    ).parsed


async def asyncio_detailed(
    widget_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
) -> Response[Union[AttachmentRef, HTTPValidationError]]:
    """Upload Widget File

     P8.7 (WS6): store one chat upload and return its ref. The file rides the
    raw request body (`Content-Type` is its type, `X-Filename` its name); the
    widget lists the returned ref on its next `POST .../message`. Strict
    untrusted-channel handling (§6.8): origin + visitor-token re-check and the
    per-visitor rate limit, then a content-type allowlist (415), a hard size
    cap (413), and a secret-scan of text uploads (422) — all before a byte is
    stored.

    Args:
        widget_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[AttachmentRef, HTTPValidationError]]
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
) -> Optional[Union[AttachmentRef, HTTPValidationError]]:
    """Upload Widget File

     P8.7 (WS6): store one chat upload and return its ref. The file rides the
    raw request body (`Content-Type` is its type, `X-Filename` its name); the
    widget lists the returned ref on its next `POST .../message`. Strict
    untrusted-channel handling (§6.8): origin + visitor-token re-check and the
    per-visitor rate limit, then a content-type allowlist (415), a hard size
    cap (413), and a secret-scan of text uploads (422) — all before a byte is
    stored.

    Args:
        widget_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[AttachmentRef, HTTPValidationError]
    """

    return (
        await asyncio_detailed(
            widget_id=widget_id,
            client=client,
        )
    ).parsed
