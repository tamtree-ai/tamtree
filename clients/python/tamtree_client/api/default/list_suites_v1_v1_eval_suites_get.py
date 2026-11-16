from http import HTTPStatus
from typing import Any, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.eval_suite_page import EvalSuitePage
from ...types import Response


def _get_kwargs() -> dict[str, Any]:
    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/v1/eval-suites",
    }

    return _kwargs


def _parse_response(*, client: Union[AuthenticatedClient, Client], response: httpx.Response) -> Optional[EvalSuitePage]:
    if response.status_code == 200:
        response_200 = EvalSuitePage.from_dict(response.json())

        return response_200
    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(*, client: Union[AuthenticatedClient, Client], response: httpx.Response) -> Response[EvalSuitePage]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: Union[AuthenticatedClient, Client],
) -> Response[EvalSuitePage]:
    """List Suites V1

     Every eval suite in the workspace (id, name, case count) — the read the
    CLI uses to resolve a suite name to its id before a headless run. A key
    limited to some projects sees the shared suites and its projects' flows'.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[EvalSuitePage]
    """

    kwargs = _get_kwargs()

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: Union[AuthenticatedClient, Client],
) -> Optional[EvalSuitePage]:
    """List Suites V1

     Every eval suite in the workspace (id, name, case count) — the read the
    CLI uses to resolve a suite name to its id before a headless run. A key
    limited to some projects sees the shared suites and its projects' flows'.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        EvalSuitePage
    """

    return sync_detailed(
        client=client,
    ).parsed


async def asyncio_detailed(
    *,
    client: Union[AuthenticatedClient, Client],
) -> Response[EvalSuitePage]:
    """List Suites V1

     Every eval suite in the workspace (id, name, case count) — the read the
    CLI uses to resolve a suite name to its id before a headless run. A key
    limited to some projects sees the shared suites and its projects' flows'.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[EvalSuitePage]
    """

    kwargs = _get_kwargs()

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: Union[AuthenticatedClient, Client],
) -> Optional[EvalSuitePage]:
    """List Suites V1

     Every eval suite in the workspace (id, name, case count) — the read the
    CLI uses to resolve a suite name to its id before a headless run. A key
    limited to some projects sees the shared suites and its projects' flows'.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        EvalSuitePage
    """

    return (
        await asyncio_detailed(
            client=client,
        )
    ).parsed
