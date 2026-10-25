from http import HTTPStatus
from typing import Any, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.flow_publish_in import FlowPublishIn
from ...models.flow_publish_out import FlowPublishOut
from ...models.http_validation_error import HTTPValidationError
from ...types import Response


def _get_kwargs(
    flow_id: str,
    *,
    body: Union["FlowPublishIn", None],
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": f"/v1/flows/{flow_id}/publish",
    }

    _kwargs["json"]: Union[None, dict[str, Any]]
    if isinstance(body, FlowPublishIn):
        _kwargs["json"] = body.to_dict()
    else:
        _kwargs["json"] = body

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: Union[AuthenticatedClient, Client], response: httpx.Response
) -> Optional[Union[FlowPublishOut, HTTPValidationError]]:
    if response.status_code == 200:
        response_200 = FlowPublishOut.from_dict(response.json())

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
) -> Response[Union[FlowPublishOut, HTTPValidationError]]:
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
    body: Union["FlowPublishIn", None],
) -> Response[Union[FlowPublishOut, HTTPValidationError]]:
    """Publish Flow V1

     Publish the draft as an immutable new version through the promotion
    gate (P9.1, shared core with the studio publish). `published` means the
    version is live; `pending_gate` means its gate evals are running — poll
    `GET /flows/{id}` until `version` reflects the candidate (or it stays put
    because the gate blocked).

    Args:
        flow_id (str):
        body (Union['FlowPublishIn', None]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[FlowPublishOut, HTTPValidationError]]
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
    body: Union["FlowPublishIn", None],
) -> Optional[Union[FlowPublishOut, HTTPValidationError]]:
    """Publish Flow V1

     Publish the draft as an immutable new version through the promotion
    gate (P9.1, shared core with the studio publish). `published` means the
    version is live; `pending_gate` means its gate evals are running — poll
    `GET /flows/{id}` until `version` reflects the candidate (or it stays put
    because the gate blocked).

    Args:
        flow_id (str):
        body (Union['FlowPublishIn', None]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[FlowPublishOut, HTTPValidationError]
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
    body: Union["FlowPublishIn", None],
) -> Response[Union[FlowPublishOut, HTTPValidationError]]:
    """Publish Flow V1

     Publish the draft as an immutable new version through the promotion
    gate (P9.1, shared core with the studio publish). `published` means the
    version is live; `pending_gate` means its gate evals are running — poll
    `GET /flows/{id}` until `version` reflects the candidate (or it stays put
    because the gate blocked).

    Args:
        flow_id (str):
        body (Union['FlowPublishIn', None]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[FlowPublishOut, HTTPValidationError]]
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
    body: Union["FlowPublishIn", None],
) -> Optional[Union[FlowPublishOut, HTTPValidationError]]:
    """Publish Flow V1

     Publish the draft as an immutable new version through the promotion
    gate (P9.1, shared core with the studio publish). `published` means the
    version is live; `pending_gate` means its gate evals are running — poll
    `GET /flows/{id}` until `version` reflects the candidate (or it stays put
    because the gate blocked).

    Args:
        flow_id (str):
        body (Union['FlowPublishIn', None]):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[FlowPublishOut, HTTPValidationError]
    """

    return (
        await asyncio_detailed(
            flow_id=flow_id,
            client=client,
            body=body,
        )
    ).parsed
