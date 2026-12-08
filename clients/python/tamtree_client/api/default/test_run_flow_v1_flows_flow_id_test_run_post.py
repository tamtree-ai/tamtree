from http import HTTPStatus
from typing import Any, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.http_validation_error import HTTPValidationError
from ...models.test_run_in import TestRunIn
from ...models.test_run_out import TestRunOut
from ...types import Response


def _get_kwargs(
    flow_id: str,
    *,
    body: Union["TestRunIn", None],
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": f"/v1/flows/{flow_id}/test-run",
    }

    _kwargs["json"]: Union[None, dict[str, Any]]
    if isinstance(body, TestRunIn):
        _kwargs["json"] = body.to_dict()
    else:
        _kwargs["json"] = body

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: Union[AuthenticatedClient, Client], response: httpx.Response
) -> Optional[Union[HTTPValidationError, TestRunOut]]:
    if response.status_code == 200:
        response_200 = TestRunOut.from_dict(response.json())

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
) -> Response[Union[HTTPValidationError, TestRunOut]]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    flow_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
    body: Union["TestRunIn", None],
) -> Response[Union[HTTPValidationError, TestRunOut]]:
    """Test Run Flow

     Run the **draft** — not the published version — behind the same budget
    and concurrency gates as any run. Returns at once with the run id and the
    plan (which steps run, which are pinned or recorded, which are dry); poll
    `GET /v1/runs/{id}` and `…/steps` for the result.

    Args:
        flow_id (str):
        body (Union['TestRunIn', None]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[HTTPValidationError, TestRunOut]]
    """

    kwargs = _get_kwargs(
        flow_id=flow_id,
        body=body,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    flow_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
    body: Union["TestRunIn", None],
) -> Optional[Union[HTTPValidationError, TestRunOut]]:
    """Test Run Flow

     Run the **draft** — not the published version — behind the same budget
    and concurrency gates as any run. Returns at once with the run id and the
    plan (which steps run, which are pinned or recorded, which are dry); poll
    `GET /v1/runs/{id}` and `…/steps` for the result.

    Args:
        flow_id (str):
        body (Union['TestRunIn', None]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[HTTPValidationError, TestRunOut]
    """

    return sync_detailed(
        flow_id=flow_id,
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    flow_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
    body: Union["TestRunIn", None],
) -> Response[Union[HTTPValidationError, TestRunOut]]:
    """Test Run Flow

     Run the **draft** — not the published version — behind the same budget
    and concurrency gates as any run. Returns at once with the run id and the
    plan (which steps run, which are pinned or recorded, which are dry); poll
    `GET /v1/runs/{id}` and `…/steps` for the result.

    Args:
        flow_id (str):
        body (Union['TestRunIn', None]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[HTTPValidationError, TestRunOut]]
    """

    kwargs = _get_kwargs(
        flow_id=flow_id,
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    flow_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
    body: Union["TestRunIn", None],
) -> Optional[Union[HTTPValidationError, TestRunOut]]:
    """Test Run Flow

     Run the **draft** — not the published version — behind the same budget
    and concurrency gates as any run. Returns at once with the run id and the
    plan (which steps run, which are pinned or recorded, which are dry); poll
    `GET /v1/runs/{id}` and `…/steps` for the result.

    Args:
        flow_id (str):
        body (Union['TestRunIn', None]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[HTTPValidationError, TestRunOut]
    """

    return (
        await asyncio_detailed(
            flow_id=flow_id,
            client=client,
            body=body,
        )
    ).parsed
