from http import HTTPStatus
from typing import Any, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.http_validation_error import HTTPValidationError
from ...models.message_accepted import MessageAccepted
from ...models.widget_cancel_in import WidgetCancelIn
from ...types import Response


def _get_kwargs(
    widget_id: str,
    *,
    body: WidgetCancelIn,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": f"/v1/widgets/{widget_id}/cancel",
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: Union[AuthenticatedClient, Client], response: httpx.Response
) -> Optional[Union[HTTPValidationError, MessageAccepted]]:
    if response.status_code == 202:
        response_202 = MessageAccepted.from_dict(response.json())

        return response_202
    if response.status_code == 422:
        response_422 = HTTPValidationError.from_dict(response.json())

        return response_422
    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: Union[AuthenticatedClient, Client], response: httpx.Response
) -> Response[Union[HTTPValidationError, MessageAccepted]]:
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
    body: WidgetCancelIn,
) -> Response[Union[HTTPValidationError, MessageAccepted]]:
    r"""Cancel Widget Run

     The visitor's own \"stop\" button: withdraw *their own* request, for any
    parked state (`input` or `approval`), not only a pending approval gate.
    Wraps `cancel_run` (v1.py) with the same auth + ownership shape as
    `post_widget_message`/`stream_widget_run` — a visitor may only cancel a
    run on a thread they own on this widget's flow, and a run they do not own
    404s rather than 403s (a 403 would confirm the run exists at all).

    Args:
        widget_id (str):
        body (WidgetCancelIn):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[HTTPValidationError, MessageAccepted]]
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
    body: WidgetCancelIn,
) -> Optional[Union[HTTPValidationError, MessageAccepted]]:
    r"""Cancel Widget Run

     The visitor's own \"stop\" button: withdraw *their own* request, for any
    parked state (`input` or `approval`), not only a pending approval gate.
    Wraps `cancel_run` (v1.py) with the same auth + ownership shape as
    `post_widget_message`/`stream_widget_run` — a visitor may only cancel a
    run on a thread they own on this widget's flow, and a run they do not own
    404s rather than 403s (a 403 would confirm the run exists at all).

    Args:
        widget_id (str):
        body (WidgetCancelIn):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[HTTPValidationError, MessageAccepted]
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
    body: WidgetCancelIn,
) -> Response[Union[HTTPValidationError, MessageAccepted]]:
    r"""Cancel Widget Run

     The visitor's own \"stop\" button: withdraw *their own* request, for any
    parked state (`input` or `approval`), not only a pending approval gate.
    Wraps `cancel_run` (v1.py) with the same auth + ownership shape as
    `post_widget_message`/`stream_widget_run` — a visitor may only cancel a
    run on a thread they own on this widget's flow, and a run they do not own
    404s rather than 403s (a 403 would confirm the run exists at all).

    Args:
        widget_id (str):
        body (WidgetCancelIn):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[HTTPValidationError, MessageAccepted]]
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
    body: WidgetCancelIn,
) -> Optional[Union[HTTPValidationError, MessageAccepted]]:
    r"""Cancel Widget Run

     The visitor's own \"stop\" button: withdraw *their own* request, for any
    parked state (`input` or `approval`), not only a pending approval gate.
    Wraps `cancel_run` (v1.py) with the same auth + ownership shape as
    `post_widget_message`/`stream_widget_run` — a visitor may only cancel a
    run on a thread they own on this widget's flow, and a run they do not own
    404s rather than 403s (a 403 would confirm the run exists at all).

    Args:
        widget_id (str):
        body (WidgetCancelIn):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[HTTPValidationError, MessageAccepted]
    """

    return (
        await asyncio_detailed(
            widget_id=widget_id,
            client=client,
            body=body,
        )
    ).parsed
