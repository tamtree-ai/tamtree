from http import HTTPStatus
from typing import Any, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.http_validation_error import HTTPValidationError
from ...models.turn_retry_accepted import TurnRetryAccepted
from ...types import Response


def _get_kwargs(
    conversation_id: str,
    run_id: str,
) -> dict[str, Any]:
    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": f"/v1/conversations/{conversation_id}/turns/{run_id}/retry",
    }

    return _kwargs


def _parse_response(
    *, client: Union[AuthenticatedClient, Client], response: httpx.Response
) -> Optional[Union[HTTPValidationError, TurnRetryAccepted]]:
    if response.status_code == 202:
        response_202 = TurnRetryAccepted.from_dict(response.json())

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
) -> Response[Union[HTTPValidationError, TurnRetryAccepted]]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    conversation_id: str,
    run_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
) -> Response[Union[HTTPValidationError, TurnRetryAccepted]]:
    """Post Conversation Turn Retry

     Retry a conversation's failed latest turn from where it failed (answer
    delivery R1). A new run resumes the turn's last checkpoint on the same
    thread: what it finished is kept, and only the unfinished work runs
    again. `409 conflict` unless the turn is the latest, failed, and failed on
    a retryable or platform error, with no turn in progress.

    Args:
        conversation_id (str):
        run_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[HTTPValidationError, TurnRetryAccepted]]
    """

    kwargs = _get_kwargs(
        conversation_id=conversation_id,
        run_id=run_id,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    conversation_id: str,
    run_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
) -> Optional[Union[HTTPValidationError, TurnRetryAccepted]]:
    """Post Conversation Turn Retry

     Retry a conversation's failed latest turn from where it failed (answer
    delivery R1). A new run resumes the turn's last checkpoint on the same
    thread: what it finished is kept, and only the unfinished work runs
    again. `409 conflict` unless the turn is the latest, failed, and failed on
    a retryable or platform error, with no turn in progress.

    Args:
        conversation_id (str):
        run_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[HTTPValidationError, TurnRetryAccepted]
    """

    return sync_detailed(
        conversation_id=conversation_id,
        run_id=run_id,
        client=client,
    ).parsed


async def asyncio_detailed(
    conversation_id: str,
    run_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
) -> Response[Union[HTTPValidationError, TurnRetryAccepted]]:
    """Post Conversation Turn Retry

     Retry a conversation's failed latest turn from where it failed (answer
    delivery R1). A new run resumes the turn's last checkpoint on the same
    thread: what it finished is kept, and only the unfinished work runs
    again. `409 conflict` unless the turn is the latest, failed, and failed on
    a retryable or platform error, with no turn in progress.

    Args:
        conversation_id (str):
        run_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[HTTPValidationError, TurnRetryAccepted]]
    """

    kwargs = _get_kwargs(
        conversation_id=conversation_id,
        run_id=run_id,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    conversation_id: str,
    run_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
) -> Optional[Union[HTTPValidationError, TurnRetryAccepted]]:
    """Post Conversation Turn Retry

     Retry a conversation's failed latest turn from where it failed (answer
    delivery R1). A new run resumes the turn's last checkpoint on the same
    thread: what it finished is kept, and only the unfinished work runs
    again. `409 conflict` unless the turn is the latest, failed, and failed on
    a retryable or platform error, with no turn in progress.

    Args:
        conversation_id (str):
        run_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[HTTPValidationError, TurnRetryAccepted]
    """

    return (
        await asyncio_detailed(
            conversation_id=conversation_id,
            run_id=run_id,
            client=client,
        )
    ).parsed
