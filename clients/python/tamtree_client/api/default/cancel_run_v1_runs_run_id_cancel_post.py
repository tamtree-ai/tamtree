from http import HTTPStatus
from typing import Any, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.http_validation_error import HTTPValidationError
from ...models.message_accepted import MessageAccepted
from ...types import Response


def _get_kwargs(
    run_id: str,
) -> dict[str, Any]:
    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": f"/v1/runs/{run_id}/cancel",
    }

    return _kwargs


def _parse_response(
    *, client: Union[AuthenticatedClient, Client], response: httpx.Response
) -> Optional[Union[HTTPValidationError, MessageAccepted]]:
    if response.status_code == 202:
        response_202 = MessageAccepted.from_dict(response.json())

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
) -> Response[Union[HTTPValidationError, MessageAccepted]]:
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
) -> Response[Union[HTTPValidationError, MessageAccepted]]:
    r"""Cancel Run

     A person asking a run to stop (P0 gap: the engine has modelled
    `cancelled` since P4.9 — the budget kill-switch, an approval gate's own
    timeout — but nothing let a *person* ask for it; a runaway or simply
    wrong run had no way to be killed).

    Requests Temporal's own workflow cancellation; the workflow's T2.1
    catch-all (`PipelineWorkflow`/`CrewWorkflow`'s outer `except
    CancelledError`) finalizes the run row once cancellation is delivered —
    this call does not wait for that, the same async contract `/human`
    already has. A parked run cancels too and ends `cancelled`, not \"still
    waiting\". Shared by the studio Stop button and the `/v1` route (engine
    API A4 — §11.2 had listed it all along); the body is `/human`'s
    `{run_id}` ack, so both async-accept routes answer alike.

    Args:
        run_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[HTTPValidationError, MessageAccepted]]
    """

    kwargs = _get_kwargs(
        run_id=run_id,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    run_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
) -> Optional[Union[HTTPValidationError, MessageAccepted]]:
    r"""Cancel Run

     A person asking a run to stop (P0 gap: the engine has modelled
    `cancelled` since P4.9 — the budget kill-switch, an approval gate's own
    timeout — but nothing let a *person* ask for it; a runaway or simply
    wrong run had no way to be killed).

    Requests Temporal's own workflow cancellation; the workflow's T2.1
    catch-all (`PipelineWorkflow`/`CrewWorkflow`'s outer `except
    CancelledError`) finalizes the run row once cancellation is delivered —
    this call does not wait for that, the same async contract `/human`
    already has. A parked run cancels too and ends `cancelled`, not \"still
    waiting\". Shared by the studio Stop button and the `/v1` route (engine
    API A4 — §11.2 had listed it all along); the body is `/human`'s
    `{run_id}` ack, so both async-accept routes answer alike.

    Args:
        run_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[HTTPValidationError, MessageAccepted]
    """

    return sync_detailed(
        run_id=run_id,
        client=client,
    ).parsed


async def asyncio_detailed(
    run_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
) -> Response[Union[HTTPValidationError, MessageAccepted]]:
    r"""Cancel Run

     A person asking a run to stop (P0 gap: the engine has modelled
    `cancelled` since P4.9 — the budget kill-switch, an approval gate's own
    timeout — but nothing let a *person* ask for it; a runaway or simply
    wrong run had no way to be killed).

    Requests Temporal's own workflow cancellation; the workflow's T2.1
    catch-all (`PipelineWorkflow`/`CrewWorkflow`'s outer `except
    CancelledError`) finalizes the run row once cancellation is delivered —
    this call does not wait for that, the same async contract `/human`
    already has. A parked run cancels too and ends `cancelled`, not \"still
    waiting\". Shared by the studio Stop button and the `/v1` route (engine
    API A4 — §11.2 had listed it all along); the body is `/human`'s
    `{run_id}` ack, so both async-accept routes answer alike.

    Args:
        run_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[HTTPValidationError, MessageAccepted]]
    """

    kwargs = _get_kwargs(
        run_id=run_id,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    run_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
) -> Optional[Union[HTTPValidationError, MessageAccepted]]:
    r"""Cancel Run

     A person asking a run to stop (P0 gap: the engine has modelled
    `cancelled` since P4.9 — the budget kill-switch, an approval gate's own
    timeout — but nothing let a *person* ask for it; a runaway or simply
    wrong run had no way to be killed).

    Requests Temporal's own workflow cancellation; the workflow's T2.1
    catch-all (`PipelineWorkflow`/`CrewWorkflow`'s outer `except
    CancelledError`) finalizes the run row once cancellation is delivered —
    this call does not wait for that, the same async contract `/human`
    already has. A parked run cancels too and ends `cancelled`, not \"still
    waiting\". Shared by the studio Stop button and the `/v1` route (engine
    API A4 — §11.2 had listed it all along); the body is `/human`'s
    `{run_id}` ack, so both async-accept routes answer alike.

    Args:
        run_id (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[HTTPValidationError, MessageAccepted]
    """

    return (
        await asyncio_detailed(
            run_id=run_id,
            client=client,
        )
    ).parsed
