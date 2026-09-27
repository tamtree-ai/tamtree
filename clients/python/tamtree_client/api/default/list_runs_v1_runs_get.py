import datetime
from http import HTTPStatus
from typing import Any, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.http_validation_error import HTTPValidationError
from ...models.run_page import RunPage
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    limit: Union[Unset, int] = 50,
    cursor: Union[None, Unset, str] = UNSET,
    flow_id: Union[None, Unset, str] = UNSET,
    status: Union[None, Unset, list[str]] = UNSET,
    since: Union[None, Unset, datetime.datetime] = UNSET,
    until: Union[None, Unset, datetime.datetime] = UNSET,
    end_user_id: Union[None, Unset, str] = UNSET,
    end_user_ref: Union[None, Unset, str] = UNSET,
) -> dict[str, Any]:
    params: dict[str, Any] = {}

    params["limit"] = limit

    json_cursor: Union[None, Unset, str]
    if isinstance(cursor, Unset):
        json_cursor = UNSET
    else:
        json_cursor = cursor
    params["cursor"] = json_cursor

    json_flow_id: Union[None, Unset, str]
    if isinstance(flow_id, Unset):
        json_flow_id = UNSET
    else:
        json_flow_id = flow_id
    params["flow_id"] = json_flow_id

    json_status: Union[None, Unset, list[str]]
    if isinstance(status, Unset):
        json_status = UNSET
    elif isinstance(status, list):
        json_status = status

    else:
        json_status = status
    params["status"] = json_status

    json_since: Union[None, Unset, str]
    if isinstance(since, Unset):
        json_since = UNSET
    elif isinstance(since, datetime.datetime):
        json_since = since.isoformat()
    else:
        json_since = since
    params["since"] = json_since

    json_until: Union[None, Unset, str]
    if isinstance(until, Unset):
        json_until = UNSET
    elif isinstance(until, datetime.datetime):
        json_until = until.isoformat()
    else:
        json_until = until
    params["until"] = json_until

    json_end_user_id: Union[None, Unset, str]
    if isinstance(end_user_id, Unset):
        json_end_user_id = UNSET
    else:
        json_end_user_id = end_user_id
    params["end_user_id"] = json_end_user_id

    json_end_user_ref: Union[None, Unset, str]
    if isinstance(end_user_ref, Unset):
        json_end_user_ref = UNSET
    else:
        json_end_user_ref = end_user_ref
    params["end_user_ref"] = json_end_user_ref

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/v1/runs",
        "params": params,
    }

    return _kwargs


def _parse_response(
    *, client: Union[AuthenticatedClient, Client], response: httpx.Response
) -> Optional[Union[HTTPValidationError, RunPage]]:
    if response.status_code == 200:
        response_200 = RunPage.from_dict(response.json())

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
) -> Response[Union[HTTPValidationError, RunPage]]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: Union[AuthenticatedClient, Client],
    limit: Union[Unset, int] = 50,
    cursor: Union[None, Unset, str] = UNSET,
    flow_id: Union[None, Unset, str] = UNSET,
    status: Union[None, Unset, list[str]] = UNSET,
    since: Union[None, Unset, datetime.datetime] = UNSET,
    until: Union[None, Unset, datetime.datetime] = UNSET,
    end_user_id: Union[None, Unset, str] = UNSET,
    end_user_ref: Union[None, Unset, str] = UNSET,
) -> Response[Union[HTTPValidationError, RunPage]]:
    """List Runs

     The workspace's runs, oldest first, cursor-paged (never offsets: the
    list grows under you, and a uuid7 cursor stays stable across an insert).

    Engine API B3 filters, all ANDed and all narrowing: `flow_id`; `status`
    (repeat it, or comma-separate, to OR values); `since`/`until` (ISO-8601,
    inclusive, on `created_at`; no offset means UTC); `metadata.<key>=<value>`
    (exact match on what `POST …/run` stored); and `end_user_id`, or the
    app's own `end_user_ref`. An `end_user_ref` never seen gives an empty page,
    not a 404.

    Args:
        limit (Union[Unset, int]):  Default: 50.
        cursor (Union[None, Unset, str]):
        flow_id (Union[None, Unset, str]):
        status (Union[None, Unset, list[str]]):
        since (Union[None, Unset, datetime.datetime]):
        until (Union[None, Unset, datetime.datetime]):
        end_user_id (Union[None, Unset, str]):
        end_user_ref (Union[None, Unset, str]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[HTTPValidationError, RunPage]]
    """

    kwargs = _get_kwargs(
        limit=limit,
        cursor=cursor,
        flow_id=flow_id,
        status=status,
        since=since,
        until=until,
        end_user_id=end_user_id,
        end_user_ref=end_user_ref,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: Union[AuthenticatedClient, Client],
    limit: Union[Unset, int] = 50,
    cursor: Union[None, Unset, str] = UNSET,
    flow_id: Union[None, Unset, str] = UNSET,
    status: Union[None, Unset, list[str]] = UNSET,
    since: Union[None, Unset, datetime.datetime] = UNSET,
    until: Union[None, Unset, datetime.datetime] = UNSET,
    end_user_id: Union[None, Unset, str] = UNSET,
    end_user_ref: Union[None, Unset, str] = UNSET,
) -> Optional[Union[HTTPValidationError, RunPage]]:
    """List Runs

     The workspace's runs, oldest first, cursor-paged (never offsets: the
    list grows under you, and a uuid7 cursor stays stable across an insert).

    Engine API B3 filters, all ANDed and all narrowing: `flow_id`; `status`
    (repeat it, or comma-separate, to OR values); `since`/`until` (ISO-8601,
    inclusive, on `created_at`; no offset means UTC); `metadata.<key>=<value>`
    (exact match on what `POST …/run` stored); and `end_user_id`, or the
    app's own `end_user_ref`. An `end_user_ref` never seen gives an empty page,
    not a 404.

    Args:
        limit (Union[Unset, int]):  Default: 50.
        cursor (Union[None, Unset, str]):
        flow_id (Union[None, Unset, str]):
        status (Union[None, Unset, list[str]]):
        since (Union[None, Unset, datetime.datetime]):
        until (Union[None, Unset, datetime.datetime]):
        end_user_id (Union[None, Unset, str]):
        end_user_ref (Union[None, Unset, str]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[HTTPValidationError, RunPage]
    """

    return sync_detailed(
        client=client,
        limit=limit,
        cursor=cursor,
        flow_id=flow_id,
        status=status,
        since=since,
        until=until,
        end_user_id=end_user_id,
        end_user_ref=end_user_ref,
    ).parsed


async def asyncio_detailed(
    *,
    client: Union[AuthenticatedClient, Client],
    limit: Union[Unset, int] = 50,
    cursor: Union[None, Unset, str] = UNSET,
    flow_id: Union[None, Unset, str] = UNSET,
    status: Union[None, Unset, list[str]] = UNSET,
    since: Union[None, Unset, datetime.datetime] = UNSET,
    until: Union[None, Unset, datetime.datetime] = UNSET,
    end_user_id: Union[None, Unset, str] = UNSET,
    end_user_ref: Union[None, Unset, str] = UNSET,
) -> Response[Union[HTTPValidationError, RunPage]]:
    """List Runs

     The workspace's runs, oldest first, cursor-paged (never offsets: the
    list grows under you, and a uuid7 cursor stays stable across an insert).

    Engine API B3 filters, all ANDed and all narrowing: `flow_id`; `status`
    (repeat it, or comma-separate, to OR values); `since`/`until` (ISO-8601,
    inclusive, on `created_at`; no offset means UTC); `metadata.<key>=<value>`
    (exact match on what `POST …/run` stored); and `end_user_id`, or the
    app's own `end_user_ref`. An `end_user_ref` never seen gives an empty page,
    not a 404.

    Args:
        limit (Union[Unset, int]):  Default: 50.
        cursor (Union[None, Unset, str]):
        flow_id (Union[None, Unset, str]):
        status (Union[None, Unset, list[str]]):
        since (Union[None, Unset, datetime.datetime]):
        until (Union[None, Unset, datetime.datetime]):
        end_user_id (Union[None, Unset, str]):
        end_user_ref (Union[None, Unset, str]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[HTTPValidationError, RunPage]]
    """

    kwargs = _get_kwargs(
        limit=limit,
        cursor=cursor,
        flow_id=flow_id,
        status=status,
        since=since,
        until=until,
        end_user_id=end_user_id,
        end_user_ref=end_user_ref,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: Union[AuthenticatedClient, Client],
    limit: Union[Unset, int] = 50,
    cursor: Union[None, Unset, str] = UNSET,
    flow_id: Union[None, Unset, str] = UNSET,
    status: Union[None, Unset, list[str]] = UNSET,
    since: Union[None, Unset, datetime.datetime] = UNSET,
    until: Union[None, Unset, datetime.datetime] = UNSET,
    end_user_id: Union[None, Unset, str] = UNSET,
    end_user_ref: Union[None, Unset, str] = UNSET,
) -> Optional[Union[HTTPValidationError, RunPage]]:
    """List Runs

     The workspace's runs, oldest first, cursor-paged (never offsets: the
    list grows under you, and a uuid7 cursor stays stable across an insert).

    Engine API B3 filters, all ANDed and all narrowing: `flow_id`; `status`
    (repeat it, or comma-separate, to OR values); `since`/`until` (ISO-8601,
    inclusive, on `created_at`; no offset means UTC); `metadata.<key>=<value>`
    (exact match on what `POST …/run` stored); and `end_user_id`, or the
    app's own `end_user_ref`. An `end_user_ref` never seen gives an empty page,
    not a 404.

    Args:
        limit (Union[Unset, int]):  Default: 50.
        cursor (Union[None, Unset, str]):
        flow_id (Union[None, Unset, str]):
        status (Union[None, Unset, list[str]]):
        since (Union[None, Unset, datetime.datetime]):
        until (Union[None, Unset, datetime.datetime]):
        end_user_id (Union[None, Unset, str]):
        end_user_ref (Union[None, Unset, str]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[HTTPValidationError, RunPage]
    """

    return (
        await asyncio_detailed(
            client=client,
            limit=limit,
            cursor=cursor,
            flow_id=flow_id,
            status=status,
            since=since,
            until=until,
            end_user_id=end_user_id,
            end_user_ref=end_user_ref,
        )
    ).parsed
