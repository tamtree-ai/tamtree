from http import HTTPStatus
from typing import Any, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.usage_summary_out import UsageSummaryOut
from ...types import Response


def _get_kwargs() -> dict[str, Any]:
    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/v1/usage/summary",
    }

    return _kwargs


def _parse_response(
    *, client: Union[AuthenticatedClient, Client], response: httpx.Response
) -> Optional[UsageSummaryOut]:
    if response.status_code == 200:
        response_200 = UsageSummaryOut.from_dict(response.json())

        return response_200
    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: Union[AuthenticatedClient, Client], response: httpx.Response
) -> Response[UsageSummaryOut]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: Union[AuthenticatedClient, Client],
) -> Response[UsageSummaryOut]:
    r"""Usage Summary V1

     Engine API A5: what this workspace has spent this month. A1's run
    rollup answers \"what did this run cost\"; this answers \"what has this
    customer spent\", the question a portal that bills or throttles asks.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[UsageSummaryOut]
    """

    kwargs = _get_kwargs()

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: Union[AuthenticatedClient, Client],
) -> Optional[UsageSummaryOut]:
    r"""Usage Summary V1

     Engine API A5: what this workspace has spent this month. A1's run
    rollup answers \"what did this run cost\"; this answers \"what has this
    customer spent\", the question a portal that bills or throttles asks.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        UsageSummaryOut
    """

    return sync_detailed(
        client=client,
    ).parsed


async def asyncio_detailed(
    *,
    client: Union[AuthenticatedClient, Client],
) -> Response[UsageSummaryOut]:
    r"""Usage Summary V1

     Engine API A5: what this workspace has spent this month. A1's run
    rollup answers \"what did this run cost\"; this answers \"what has this
    customer spent\", the question a portal that bills or throttles asks.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[UsageSummaryOut]
    """

    kwargs = _get_kwargs()

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: Union[AuthenticatedClient, Client],
) -> Optional[UsageSummaryOut]:
    r"""Usage Summary V1

     Engine API A5: what this workspace has spent this month. A1's run
    rollup answers \"what did this run cost\"; this answers \"what has this
    customer spent\", the question a portal that bills or throttles asks.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        UsageSummaryOut
    """

    return (
        await asyncio_detailed(
            client=client,
        )
    ).parsed
