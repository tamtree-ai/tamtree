from http import HTTPStatus
from typing import Any, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.http_validation_error import HTTPValidationError
from ...models.widget_conversation_in import WidgetConversationIn
from ...models.widget_conversation_out import WidgetConversationOut
from ...types import Response


def _get_kwargs(
    widget_id: str,
    *,
    body: Union["WidgetConversationIn", None],
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": f"/v1/widgets/{widget_id}/conversation",
    }

    _kwargs["json"]: Union[None, dict[str, Any]]
    if isinstance(body, WidgetConversationIn):
        _kwargs["json"] = body.to_dict()
    else:
        _kwargs["json"] = body

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: Union[AuthenticatedClient, Client], response: httpx.Response
) -> Optional[Union[HTTPValidationError, WidgetConversationOut]]:
    if response.status_code == 201:
        response_201 = WidgetConversationOut.from_dict(response.json())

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
) -> Response[Union[HTTPValidationError, WidgetConversationOut]]:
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
    body: Union["WidgetConversationIn", None],
) -> Response[Union[HTTPValidationError, WidgetConversationOut]]:
    r"""Open Widget Conversation

     Open (or reuse) the visitor's durable thread on the widget's crew flow.
    The thread binds the visitor as an `end_users` identity → untrusted
    channel (§6.8) + cross-session memory (P6.4). `body.new` (the widget's
    \"New chat\" button) skips the reuse and always opens a fresh thread.

    Args:
        widget_id (str):
        body (Union['WidgetConversationIn', None]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[HTTPValidationError, WidgetConversationOut]]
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
    body: Union["WidgetConversationIn", None],
) -> Optional[Union[HTTPValidationError, WidgetConversationOut]]:
    r"""Open Widget Conversation

     Open (or reuse) the visitor's durable thread on the widget's crew flow.
    The thread binds the visitor as an `end_users` identity → untrusted
    channel (§6.8) + cross-session memory (P6.4). `body.new` (the widget's
    \"New chat\" button) skips the reuse and always opens a fresh thread.

    Args:
        widget_id (str):
        body (Union['WidgetConversationIn', None]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[HTTPValidationError, WidgetConversationOut]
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
    body: Union["WidgetConversationIn", None],
) -> Response[Union[HTTPValidationError, WidgetConversationOut]]:
    r"""Open Widget Conversation

     Open (or reuse) the visitor's durable thread on the widget's crew flow.
    The thread binds the visitor as an `end_users` identity → untrusted
    channel (§6.8) + cross-session memory (P6.4). `body.new` (the widget's
    \"New chat\" button) skips the reuse and always opens a fresh thread.

    Args:
        widget_id (str):
        body (Union['WidgetConversationIn', None]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[HTTPValidationError, WidgetConversationOut]]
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
    body: Union["WidgetConversationIn", None],
) -> Optional[Union[HTTPValidationError, WidgetConversationOut]]:
    r"""Open Widget Conversation

     Open (or reuse) the visitor's durable thread on the widget's crew flow.
    The thread binds the visitor as an `end_users` identity → untrusted
    channel (§6.8) + cross-session memory (P6.4). `body.new` (the widget's
    \"New chat\" button) skips the reuse and always opens a fresh thread.

    Args:
        widget_id (str):
        body (Union['WidgetConversationIn', None]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[HTTPValidationError, WidgetConversationOut]
    """

    return (
        await asyncio_detailed(
            widget_id=widget_id,
            client=client,
            body=body,
        )
    ).parsed
