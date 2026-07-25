from http import HTTPStatus
from typing import Any, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.eval_run_create import EvalRunCreate
from ...models.eval_run_out import EvalRunOut
from ...models.http_validation_error import HTTPValidationError
from ...types import Response


def _get_kwargs(
    suite_id: str,
    *,
    body: EvalRunCreate,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": f"/v1/eval-suites/{suite_id}/run",
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: Union[AuthenticatedClient, Client], response: httpx.Response
) -> Optional[Union[EvalRunOut, HTTPValidationError]]:
    if response.status_code == 202:
        response_202 = EvalRunOut.from_dict(response.json())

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
) -> Response[Union[EvalRunOut, HTTPValidationError]]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    suite_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
    body: EvalRunCreate,
) -> Response[Union[EvalRunOut, HTTPValidationError]]:
    """Trigger Eval Run V1

     Run the suite against a flow's published version headlessly (202): every
    case fans out as a child run through the tamtree-system ``EvalRunWorkflow``,
    exactly as the studio trigger does. Poll ``GET …/runs/{eval_run_id}`` for the
    verdict.

    Args:
        suite_id (str):
        body (EvalRunCreate):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[EvalRunOut, HTTPValidationError]]
    """

    kwargs = _get_kwargs(
        suite_id=suite_id,
        body=body,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    suite_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
    body: EvalRunCreate,
) -> Optional[Union[EvalRunOut, HTTPValidationError]]:
    """Trigger Eval Run V1

     Run the suite against a flow's published version headlessly (202): every
    case fans out as a child run through the tamtree-system ``EvalRunWorkflow``,
    exactly as the studio trigger does. Poll ``GET …/runs/{eval_run_id}`` for the
    verdict.

    Args:
        suite_id (str):
        body (EvalRunCreate):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[EvalRunOut, HTTPValidationError]
    """

    return sync_detailed(
        suite_id=suite_id,
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    suite_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
    body: EvalRunCreate,
) -> Response[Union[EvalRunOut, HTTPValidationError]]:
    """Trigger Eval Run V1

     Run the suite against a flow's published version headlessly (202): every
    case fans out as a child run through the tamtree-system ``EvalRunWorkflow``,
    exactly as the studio trigger does. Poll ``GET …/runs/{eval_run_id}`` for the
    verdict.

    Args:
        suite_id (str):
        body (EvalRunCreate):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[EvalRunOut, HTTPValidationError]]
    """

    kwargs = _get_kwargs(
        suite_id=suite_id,
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    suite_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
    body: EvalRunCreate,
) -> Optional[Union[EvalRunOut, HTTPValidationError]]:
    """Trigger Eval Run V1

     Run the suite against a flow's published version headlessly (202): every
    case fans out as a child run through the tamtree-system ``EvalRunWorkflow``,
    exactly as the studio trigger does. Poll ``GET …/runs/{eval_run_id}`` for the
    verdict.

    Args:
        suite_id (str):
        body (EvalRunCreate):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[EvalRunOut, HTTPValidationError]
    """

    return (
        await asyncio_detailed(
            suite_id=suite_id,
            client=client,
            body=body,
        )
    ).parsed
