from http import HTTPStatus
from typing import Any, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.http_validation_error import HTTPValidationError
from ...models.replay_in import ReplayIn
from ...models.run_detail import RunDetail
from ...types import Response


def _get_kwargs(
    run_id: str,
    *,
    body: ReplayIn,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": f"/v1/runs/{run_id}/replay",
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: Union[AuthenticatedClient, Client], response: httpx.Response
) -> Optional[Union[HTTPValidationError, RunDetail]]:
    if response.status_code == 200:
        response_200 = RunDetail.from_dict(response.json())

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
) -> Response[Union[HTTPValidationError, RunDetail]]:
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
    body: ReplayIn,
) -> Response[Union[HTTPValidationError, RunDetail]]:
    """Replay Run

     Re-run an existing run from one node (WS1 partial execution over `/v1`).
    Every step feeding `from_step` is replayed from the *original* run's recorded
    output as a pinned input — so it does not re-execute — while `from_step` and
    everything downstream run fresh. The replay is a brand-new run carrying a
    definition snapshot (`flow_version = 0`, the same shape as an editor
    test-run); the original run is never mutated. Returns 202 with the new run;
    follow it on `GET /v1/runs/{id}/stream`.

    422 if `from_step` is not in the flow, or an upstream step it depends on has
    no recorded output in the original run (nothing to pin — you can only replay
    from a node whose inputs were actually produced).

    Args:
        run_id (str):
        body (ReplayIn): Replay a run from one node: `from_step` is the node id to re-execute.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[HTTPValidationError, RunDetail]]
    """

    kwargs = _get_kwargs(
        run_id=run_id,
        body=body,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    run_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
    body: ReplayIn,
) -> Optional[Union[HTTPValidationError, RunDetail]]:
    """Replay Run

     Re-run an existing run from one node (WS1 partial execution over `/v1`).
    Every step feeding `from_step` is replayed from the *original* run's recorded
    output as a pinned input — so it does not re-execute — while `from_step` and
    everything downstream run fresh. The replay is a brand-new run carrying a
    definition snapshot (`flow_version = 0`, the same shape as an editor
    test-run); the original run is never mutated. Returns 202 with the new run;
    follow it on `GET /v1/runs/{id}/stream`.

    422 if `from_step` is not in the flow, or an upstream step it depends on has
    no recorded output in the original run (nothing to pin — you can only replay
    from a node whose inputs were actually produced).

    Args:
        run_id (str):
        body (ReplayIn): Replay a run from one node: `from_step` is the node id to re-execute.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[HTTPValidationError, RunDetail]
    """

    return sync_detailed(
        run_id=run_id,
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    run_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
    body: ReplayIn,
) -> Response[Union[HTTPValidationError, RunDetail]]:
    """Replay Run

     Re-run an existing run from one node (WS1 partial execution over `/v1`).
    Every step feeding `from_step` is replayed from the *original* run's recorded
    output as a pinned input — so it does not re-execute — while `from_step` and
    everything downstream run fresh. The replay is a brand-new run carrying a
    definition snapshot (`flow_version = 0`, the same shape as an editor
    test-run); the original run is never mutated. Returns 202 with the new run;
    follow it on `GET /v1/runs/{id}/stream`.

    422 if `from_step` is not in the flow, or an upstream step it depends on has
    no recorded output in the original run (nothing to pin — you can only replay
    from a node whose inputs were actually produced).

    Args:
        run_id (str):
        body (ReplayIn): Replay a run from one node: `from_step` is the node id to re-execute.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[HTTPValidationError, RunDetail]]
    """

    kwargs = _get_kwargs(
        run_id=run_id,
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    run_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
    body: ReplayIn,
) -> Optional[Union[HTTPValidationError, RunDetail]]:
    """Replay Run

     Re-run an existing run from one node (WS1 partial execution over `/v1`).
    Every step feeding `from_step` is replayed from the *original* run's recorded
    output as a pinned input — so it does not re-execute — while `from_step` and
    everything downstream run fresh. The replay is a brand-new run carrying a
    definition snapshot (`flow_version = 0`, the same shape as an editor
    test-run); the original run is never mutated. Returns 202 with the new run;
    follow it on `GET /v1/runs/{id}/stream`.

    422 if `from_step` is not in the flow, or an upstream step it depends on has
    no recorded output in the original run (nothing to pin — you can only replay
    from a node whose inputs were actually produced).

    Args:
        run_id (str):
        body (ReplayIn): Replay a run from one node: `from_step` is the node id to re-execute.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[HTTPValidationError, RunDetail]
    """

    return (
        await asyncio_detailed(
            run_id=run_id,
            client=client,
            body=body,
        )
    ).parsed
