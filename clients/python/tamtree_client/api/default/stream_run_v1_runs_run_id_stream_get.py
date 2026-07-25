from http import HTTPStatus
from typing import Any, Optional, Union, cast

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.http_validation_error import HTTPValidationError
from ...types import Response


def _get_kwargs(
    run_id: str,
) -> dict[str, Any]:
    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": f"/v1/runs/{run_id}/stream",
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
    run_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
) -> Response[Union[Any, HTTPValidationError]]:
    """Stream Run

     §6.10 run lifecycle stream as Server-Sent Events for an external client
    (CW1) — the same stream the studio consumes, now on the public `/v1`
    surface so integrations get pushed think/act/observe/token/…→`run_complete`
    frames instead of polling `GET …/runs/{id}`.

    `Last-Event-ID` (header or `?after=`) replays from exactly that stream
    position; `?tokens=false` omits the best-effort live token deltas (and their
    pub/sub channel). Replayed lifecycle events never carry tokens (§6.10). The
    stream ends after the terminal event; a run already finished at connect ends
    after a short grace if its stream has expired (fall back to `GET …/steps`).
    The P9.7 concurrency permit taken in `_v1_auth` is held for the connection's
    lifetime, so a long-lived stream counts against the key's `max_concurrency`.

    Args:
        run_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[Any, HTTPValidationError]]
    """

    kwargs = _get_kwargs(
        run_id=run_id,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    run_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
) -> Optional[Union[Any, HTTPValidationError]]:
    """Stream Run

     §6.10 run lifecycle stream as Server-Sent Events for an external client
    (CW1) — the same stream the studio consumes, now on the public `/v1`
    surface so integrations get pushed think/act/observe/token/…→`run_complete`
    frames instead of polling `GET …/runs/{id}`.

    `Last-Event-ID` (header or `?after=`) replays from exactly that stream
    position; `?tokens=false` omits the best-effort live token deltas (and their
    pub/sub channel). Replayed lifecycle events never carry tokens (§6.10). The
    stream ends after the terminal event; a run already finished at connect ends
    after a short grace if its stream has expired (fall back to `GET …/steps`).
    The P9.7 concurrency permit taken in `_v1_auth` is held for the connection's
    lifetime, so a long-lived stream counts against the key's `max_concurrency`.

    Args:
        run_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[Any, HTTPValidationError]
    """

    return sync_detailed(
        run_id=run_id,
        client=client,
    ).parsed


async def asyncio_detailed(
    run_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
) -> Response[Union[Any, HTTPValidationError]]:
    """Stream Run

     §6.10 run lifecycle stream as Server-Sent Events for an external client
    (CW1) — the same stream the studio consumes, now on the public `/v1`
    surface so integrations get pushed think/act/observe/token/…→`run_complete`
    frames instead of polling `GET …/runs/{id}`.

    `Last-Event-ID` (header or `?after=`) replays from exactly that stream
    position; `?tokens=false` omits the best-effort live token deltas (and their
    pub/sub channel). Replayed lifecycle events never carry tokens (§6.10). The
    stream ends after the terminal event; a run already finished at connect ends
    after a short grace if its stream has expired (fall back to `GET …/steps`).
    The P9.7 concurrency permit taken in `_v1_auth` is held for the connection's
    lifetime, so a long-lived stream counts against the key's `max_concurrency`.

    Args:
        run_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[Any, HTTPValidationError]]
    """

    kwargs = _get_kwargs(
        run_id=run_id,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    run_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
) -> Optional[Union[Any, HTTPValidationError]]:
    """Stream Run

     §6.10 run lifecycle stream as Server-Sent Events for an external client
    (CW1) — the same stream the studio consumes, now on the public `/v1`
    surface so integrations get pushed think/act/observe/token/…→`run_complete`
    frames instead of polling `GET …/runs/{id}`.

    `Last-Event-ID` (header or `?after=`) replays from exactly that stream
    position; `?tokens=false` omits the best-effort live token deltas (and their
    pub/sub channel). Replayed lifecycle events never carry tokens (§6.10). The
    stream ends after the terminal event; a run already finished at connect ends
    after a short grace if its stream has expired (fall back to `GET …/steps`).
    The P9.7 concurrency permit taken in `_v1_auth` is held for the connection's
    lifetime, so a long-lived stream counts against the key's `max_concurrency`.

    Args:
        run_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[Any, HTTPValidationError]
    """

    return (
        await asyncio_detailed(
            run_id=run_id,
            client=client,
        )
    ).parsed
