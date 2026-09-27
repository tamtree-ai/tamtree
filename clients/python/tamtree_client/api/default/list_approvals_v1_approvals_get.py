from http import HTTPStatus
from typing import Any, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.approval_page import ApprovalPage
from ...models.http_validation_error import HTTPValidationError
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    limit: Union[Unset, int] = 50,
    cursor: Union[None, Unset, str] = UNSET,
    flow_id: Union[None, Unset, str] = UNSET,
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
        "url": "/v1/approvals",
        "params": params,
    }

    return _kwargs


def _parse_response(
    *, client: Union[AuthenticatedClient, Client], response: httpx.Response
) -> Optional[Union[ApprovalPage, HTTPValidationError]]:
    if response.status_code == 200:
        response_200 = ApprovalPage.from_dict(response.json())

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
) -> Response[Union[ApprovalPage, HTTPValidationError]]:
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
    end_user_id: Union[None, Unset, str] = UNSET,
    end_user_ref: Union[None, Unset, str] = UNSET,
) -> Response[Union[ApprovalPage, HTTPValidationError]]:
    """List Approvals

     Every run waiting on a person, oldest first, cursor-paged (engine API
    C1/C2). The same set as `GET /v1/runs?status=awaiting_human` with the
    same filters (`flow_id`, `metadata.<key>=<value>`, `end_user_id` or
    `end_user_ref`); each item adds what its gate asks.

    Answer with `POST /v1/runs/{run_id}/human`. **A 409 there is information,
    not a transient failure**: someone answered first, or the deadline
    passed. Refetch this list; never retry the decision.

    Args:
        limit (Union[Unset, int]):  Default: 50.
        cursor (Union[None, Unset, str]):
        flow_id (Union[None, Unset, str]):
        end_user_id (Union[None, Unset, str]):
        end_user_ref (Union[None, Unset, str]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[ApprovalPage, HTTPValidationError]]
    """

    kwargs = _get_kwargs(
        limit=limit,
        cursor=cursor,
        flow_id=flow_id,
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
    end_user_id: Union[None, Unset, str] = UNSET,
    end_user_ref: Union[None, Unset, str] = UNSET,
) -> Optional[Union[ApprovalPage, HTTPValidationError]]:
    """List Approvals

     Every run waiting on a person, oldest first, cursor-paged (engine API
    C1/C2). The same set as `GET /v1/runs?status=awaiting_human` with the
    same filters (`flow_id`, `metadata.<key>=<value>`, `end_user_id` or
    `end_user_ref`); each item adds what its gate asks.

    Answer with `POST /v1/runs/{run_id}/human`. **A 409 there is information,
    not a transient failure**: someone answered first, or the deadline
    passed. Refetch this list; never retry the decision.

    Args:
        limit (Union[Unset, int]):  Default: 50.
        cursor (Union[None, Unset, str]):
        flow_id (Union[None, Unset, str]):
        end_user_id (Union[None, Unset, str]):
        end_user_ref (Union[None, Unset, str]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[ApprovalPage, HTTPValidationError]
    """

    return sync_detailed(
        client=client,
        limit=limit,
        cursor=cursor,
        flow_id=flow_id,
        end_user_id=end_user_id,
        end_user_ref=end_user_ref,
    ).parsed


async def asyncio_detailed(
    *,
    client: Union[AuthenticatedClient, Client],
    limit: Union[Unset, int] = 50,
    cursor: Union[None, Unset, str] = UNSET,
    flow_id: Union[None, Unset, str] = UNSET,
    end_user_id: Union[None, Unset, str] = UNSET,
    end_user_ref: Union[None, Unset, str] = UNSET,
) -> Response[Union[ApprovalPage, HTTPValidationError]]:
    """List Approvals

     Every run waiting on a person, oldest first, cursor-paged (engine API
    C1/C2). The same set as `GET /v1/runs?status=awaiting_human` with the
    same filters (`flow_id`, `metadata.<key>=<value>`, `end_user_id` or
    `end_user_ref`); each item adds what its gate asks.

    Answer with `POST /v1/runs/{run_id}/human`. **A 409 there is information,
    not a transient failure**: someone answered first, or the deadline
    passed. Refetch this list; never retry the decision.

    Args:
        limit (Union[Unset, int]):  Default: 50.
        cursor (Union[None, Unset, str]):
        flow_id (Union[None, Unset, str]):
        end_user_id (Union[None, Unset, str]):
        end_user_ref (Union[None, Unset, str]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[ApprovalPage, HTTPValidationError]]
    """

    kwargs = _get_kwargs(
        limit=limit,
        cursor=cursor,
        flow_id=flow_id,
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
    end_user_id: Union[None, Unset, str] = UNSET,
    end_user_ref: Union[None, Unset, str] = UNSET,
) -> Optional[Union[ApprovalPage, HTTPValidationError]]:
    """List Approvals

     Every run waiting on a person, oldest first, cursor-paged (engine API
    C1/C2). The same set as `GET /v1/runs?status=awaiting_human` with the
    same filters (`flow_id`, `metadata.<key>=<value>`, `end_user_id` or
    `end_user_ref`); each item adds what its gate asks.

    Answer with `POST /v1/runs/{run_id}/human`. **A 409 there is information,
    not a transient failure**: someone answered first, or the deadline
    passed. Refetch this list; never retry the decision.

    Args:
        limit (Union[Unset, int]):  Default: 50.
        cursor (Union[None, Unset, str]):
        flow_id (Union[None, Unset, str]):
        end_user_id (Union[None, Unset, str]):
        end_user_ref (Union[None, Unset, str]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[ApprovalPage, HTTPValidationError]
    """

    return (
        await asyncio_detailed(
            client=client,
            limit=limit,
            cursor=cursor,
            flow_id=flow_id,
            end_user_id=end_user_id,
            end_user_ref=end_user_ref,
        )
    ).parsed
