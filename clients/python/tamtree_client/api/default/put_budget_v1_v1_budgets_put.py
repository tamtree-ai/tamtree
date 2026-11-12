from http import HTTPStatus
from typing import Any, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.budget_in import BudgetIn
from ...models.http_validation_error import HTTPValidationError
from ...models.put_budget_v1v1_budgets_put_response_put_budget_v1v1_budgets_put import (
    PutBudgetV1V1BudgetsPutResponsePutBudgetV1V1BudgetsPut,
)
from ...types import Response


def _get_kwargs(
    *,
    body: BudgetIn,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "put",
        "url": "/v1/budgets",
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: Union[AuthenticatedClient, Client], response: httpx.Response
) -> Optional[Union[HTTPValidationError, PutBudgetV1V1BudgetsPutResponsePutBudgetV1V1BudgetsPut]]:
    if response.status_code == 200:
        response_200 = PutBudgetV1V1BudgetsPutResponsePutBudgetV1V1BudgetsPut.from_dict(response.json())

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
) -> Response[Union[HTTPValidationError, PutBudgetV1V1BudgetsPutResponsePutBudgetV1V1BudgetsPut]]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: Union[AuthenticatedClient, Client],
    body: BudgetIn,
) -> Response[Union[HTTPValidationError, PutBudgetV1V1BudgetsPutResponsePutBudgetV1V1BudgetsPut]]:
    """Put Budget V1

     Set the workspace's monthly spend cap. Runs are refused (402) once it
    is spent.

    Args:
        body (BudgetIn):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[HTTPValidationError, PutBudgetV1V1BudgetsPutResponsePutBudgetV1V1BudgetsPut]]
    """

    kwargs = _get_kwargs(
        body=body,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: Union[AuthenticatedClient, Client],
    body: BudgetIn,
) -> Optional[Union[HTTPValidationError, PutBudgetV1V1BudgetsPutResponsePutBudgetV1V1BudgetsPut]]:
    """Put Budget V1

     Set the workspace's monthly spend cap. Runs are refused (402) once it
    is spent.

    Args:
        body (BudgetIn):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[HTTPValidationError, PutBudgetV1V1BudgetsPutResponsePutBudgetV1V1BudgetsPut]
    """

    return sync_detailed(
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    *,
    client: Union[AuthenticatedClient, Client],
    body: BudgetIn,
) -> Response[Union[HTTPValidationError, PutBudgetV1V1BudgetsPutResponsePutBudgetV1V1BudgetsPut]]:
    """Put Budget V1

     Set the workspace's monthly spend cap. Runs are refused (402) once it
    is spent.

    Args:
        body (BudgetIn):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[HTTPValidationError, PutBudgetV1V1BudgetsPutResponsePutBudgetV1V1BudgetsPut]]
    """

    kwargs = _get_kwargs(
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: Union[AuthenticatedClient, Client],
    body: BudgetIn,
) -> Optional[Union[HTTPValidationError, PutBudgetV1V1BudgetsPutResponsePutBudgetV1V1BudgetsPut]]:
    """Put Budget V1

     Set the workspace's monthly spend cap. Runs are refused (402) once it
    is spent.

    Args:
        body (BudgetIn):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[HTTPValidationError, PutBudgetV1V1BudgetsPutResponsePutBudgetV1V1BudgetsPut]
    """

    return (
        await asyncio_detailed(
            client=client,
            body=body,
        )
    ).parsed
