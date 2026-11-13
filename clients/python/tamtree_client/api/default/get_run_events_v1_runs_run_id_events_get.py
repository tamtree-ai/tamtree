from http import HTTPStatus
from typing import Any, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.http_validation_error import HTTPValidationError
from ...models.run_event_v1_page import RunEventV1Page
from ...types import UNSET, Response, Unset


def _get_kwargs(
    run_id: str,
    *,
    after_seq: Union[Unset, int] = 0,
    types: Union[None, Unset, str] = UNSET,
    limit: Union[Unset, int] = 200,
    cursor: Union[None, Unset, str] = UNSET,
) -> dict[str, Any]:
    params: dict[str, Any] = {}

    params["after_seq"] = after_seq

    json_types: Union[None, Unset, str]
    if isinstance(types, Unset):
        json_types = UNSET
    else:
        json_types = types
    params["types"] = json_types

    params["limit"] = limit

    json_cursor: Union[None, Unset, str]
    if isinstance(cursor, Unset):
        json_cursor = UNSET
    else:
        json_cursor = cursor
    params["cursor"] = json_cursor

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": f"/v1/runs/{run_id}/events",
        "params": params,
    }

    return _kwargs


def _parse_response(
    *, client: Union[AuthenticatedClient, Client], response: httpx.Response
) -> Optional[Union[HTTPValidationError, RunEventV1Page]]:
    if response.status_code == 200:
        response_200 = RunEventV1Page.from_dict(response.json())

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
) -> Response[Union[HTTPValidationError, RunEventV1Page]]:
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
    after_seq: Union[Unset, int] = 0,
    types: Union[None, Unset, str] = UNSET,
    limit: Union[Unset, int] = 200,
    cursor: Union[None, Unset, str] = UNSET,
) -> Response[Union[HTTPValidationError, RunEventV1Page]]:
    """Get Run Events

     Engine API A3: the persisted twin of `…/stream` — how an app rebuilds a
    finished run's trace, `awaiting_human` payload included, without having
    held a stream open. `cursor` (a previous page's `next_cursor`) wins over
    `after_seq`; `types` is a comma-separated event filter.

    `token` events are absent (never persisted, §6.10). Captured LLM
    prompt/response bodies are unreachable from `/v1` at any `seq`: they live
    behind the studio's capture setting, and the object key that points at
    one (`payload_ref`) is stripped here rather than handed to a client that
    has no route to resolve it. The same goes for what capture adds to the tool
    rows (conversation debugging T6b): a tool call's `arguments` follow the
    prompt rule, and a whole result's `result_ref` is another such key.

    Args:
        run_id (str):
        after_seq (Union[Unset, int]):  Default: 0.
        types (Union[None, Unset, str]):
        limit (Union[Unset, int]):  Default: 200.
        cursor (Union[None, Unset, str]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[HTTPValidationError, RunEventV1Page]]
    """

    kwargs = _get_kwargs(
        run_id=run_id,
        after_seq=after_seq,
        types=types,
        limit=limit,
        cursor=cursor,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    run_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
    after_seq: Union[Unset, int] = 0,
    types: Union[None, Unset, str] = UNSET,
    limit: Union[Unset, int] = 200,
    cursor: Union[None, Unset, str] = UNSET,
) -> Optional[Union[HTTPValidationError, RunEventV1Page]]:
    """Get Run Events

     Engine API A3: the persisted twin of `…/stream` — how an app rebuilds a
    finished run's trace, `awaiting_human` payload included, without having
    held a stream open. `cursor` (a previous page's `next_cursor`) wins over
    `after_seq`; `types` is a comma-separated event filter.

    `token` events are absent (never persisted, §6.10). Captured LLM
    prompt/response bodies are unreachable from `/v1` at any `seq`: they live
    behind the studio's capture setting, and the object key that points at
    one (`payload_ref`) is stripped here rather than handed to a client that
    has no route to resolve it. The same goes for what capture adds to the tool
    rows (conversation debugging T6b): a tool call's `arguments` follow the
    prompt rule, and a whole result's `result_ref` is another such key.

    Args:
        run_id (str):
        after_seq (Union[Unset, int]):  Default: 0.
        types (Union[None, Unset, str]):
        limit (Union[Unset, int]):  Default: 200.
        cursor (Union[None, Unset, str]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[HTTPValidationError, RunEventV1Page]
    """

    return sync_detailed(
        run_id=run_id,
        client=client,
        after_seq=after_seq,
        types=types,
        limit=limit,
        cursor=cursor,
    ).parsed


async def asyncio_detailed(
    run_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
    after_seq: Union[Unset, int] = 0,
    types: Union[None, Unset, str] = UNSET,
    limit: Union[Unset, int] = 200,
    cursor: Union[None, Unset, str] = UNSET,
) -> Response[Union[HTTPValidationError, RunEventV1Page]]:
    """Get Run Events

     Engine API A3: the persisted twin of `…/stream` — how an app rebuilds a
    finished run's trace, `awaiting_human` payload included, without having
    held a stream open. `cursor` (a previous page's `next_cursor`) wins over
    `after_seq`; `types` is a comma-separated event filter.

    `token` events are absent (never persisted, §6.10). Captured LLM
    prompt/response bodies are unreachable from `/v1` at any `seq`: they live
    behind the studio's capture setting, and the object key that points at
    one (`payload_ref`) is stripped here rather than handed to a client that
    has no route to resolve it. The same goes for what capture adds to the tool
    rows (conversation debugging T6b): a tool call's `arguments` follow the
    prompt rule, and a whole result's `result_ref` is another such key.

    Args:
        run_id (str):
        after_seq (Union[Unset, int]):  Default: 0.
        types (Union[None, Unset, str]):
        limit (Union[Unset, int]):  Default: 200.
        cursor (Union[None, Unset, str]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[HTTPValidationError, RunEventV1Page]]
    """

    kwargs = _get_kwargs(
        run_id=run_id,
        after_seq=after_seq,
        types=types,
        limit=limit,
        cursor=cursor,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    run_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
    after_seq: Union[Unset, int] = 0,
    types: Union[None, Unset, str] = UNSET,
    limit: Union[Unset, int] = 200,
    cursor: Union[None, Unset, str] = UNSET,
) -> Optional[Union[HTTPValidationError, RunEventV1Page]]:
    """Get Run Events

     Engine API A3: the persisted twin of `…/stream` — how an app rebuilds a
    finished run's trace, `awaiting_human` payload included, without having
    held a stream open. `cursor` (a previous page's `next_cursor`) wins over
    `after_seq`; `types` is a comma-separated event filter.

    `token` events are absent (never persisted, §6.10). Captured LLM
    prompt/response bodies are unreachable from `/v1` at any `seq`: they live
    behind the studio's capture setting, and the object key that points at
    one (`payload_ref`) is stripped here rather than handed to a client that
    has no route to resolve it. The same goes for what capture adds to the tool
    rows (conversation debugging T6b): a tool call's `arguments` follow the
    prompt rule, and a whole result's `result_ref` is another such key.

    Args:
        run_id (str):
        after_seq (Union[Unset, int]):  Default: 0.
        types (Union[None, Unset, str]):
        limit (Union[Unset, int]):  Default: 200.
        cursor (Union[None, Unset, str]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[HTTPValidationError, RunEventV1Page]
    """

    return (
        await asyncio_detailed(
            run_id=run_id,
            client=client,
            after_seq=after_seq,
            types=types,
            limit=limit,
            cursor=cursor,
        )
    ).parsed
