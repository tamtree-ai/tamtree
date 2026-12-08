from http import HTTPStatus
from typing import Any, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.eval_run_detail import EvalRunDetail
from ...models.http_validation_error import HTTPValidationError
from ...types import Response


def _get_kwargs(
    suite_id: str,
    eval_run_id: str,
) -> dict[str, Any]:
    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": f"/v1/eval-suites/{suite_id}/runs/{eval_run_id}",
    }

    return _kwargs


def _parse_response(
    *, client: Union[AuthenticatedClient, Client], response: httpx.Response
) -> Optional[Union[EvalRunDetail, HTTPValidationError]]:
    if response.status_code == 200:
        response_200 = EvalRunDetail.from_dict(response.json())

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
) -> Response[Union[EvalRunDetail, HTTPValidationError]]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    suite_id: str,
    eval_run_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
) -> Response[Union[EvalRunDetail, HTTPValidationError]]:
    """Get Eval Run V1

     Poll one eval run to its verdict: ``status`` reaches ``succeeded`` (with a
    weighted ``score`` in ``[0,1]``) or ``failed`` (``error`` set), and
    ``results`` carries the per-case outcomes the CLI prints with ``--json``.

    Args:
        suite_id (str):
        eval_run_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[EvalRunDetail, HTTPValidationError]]
    """

    kwargs = _get_kwargs(
        suite_id=suite_id,
        eval_run_id=eval_run_id,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    suite_id: str,
    eval_run_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
) -> Optional[Union[EvalRunDetail, HTTPValidationError]]:
    """Get Eval Run V1

     Poll one eval run to its verdict: ``status`` reaches ``succeeded`` (with a
    weighted ``score`` in ``[0,1]``) or ``failed`` (``error`` set), and
    ``results`` carries the per-case outcomes the CLI prints with ``--json``.

    Args:
        suite_id (str):
        eval_run_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[EvalRunDetail, HTTPValidationError]
    """

    return sync_detailed(
        suite_id=suite_id,
        eval_run_id=eval_run_id,
        client=client,
    ).parsed


async def asyncio_detailed(
    suite_id: str,
    eval_run_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
) -> Response[Union[EvalRunDetail, HTTPValidationError]]:
    """Get Eval Run V1

     Poll one eval run to its verdict: ``status`` reaches ``succeeded`` (with a
    weighted ``score`` in ``[0,1]``) or ``failed`` (``error`` set), and
    ``results`` carries the per-case outcomes the CLI prints with ``--json``.

    Args:
        suite_id (str):
        eval_run_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[EvalRunDetail, HTTPValidationError]]
    """

    kwargs = _get_kwargs(
        suite_id=suite_id,
        eval_run_id=eval_run_id,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    suite_id: str,
    eval_run_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
) -> Optional[Union[EvalRunDetail, HTTPValidationError]]:
    """Get Eval Run V1

     Poll one eval run to its verdict: ``status`` reaches ``succeeded`` (with a
    weighted ``score`` in ``[0,1]``) or ``failed`` (``error`` set), and
    ``results`` carries the per-case outcomes the CLI prints with ``--json``.

    Args:
        suite_id (str):
        eval_run_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[EvalRunDetail, HTTPValidationError]
    """

    return (
        await asyncio_detailed(
            suite_id=suite_id,
            eval_run_id=eval_run_id,
            client=client,
        )
    ).parsed
