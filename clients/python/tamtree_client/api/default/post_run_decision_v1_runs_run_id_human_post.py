from http import HTTPStatus
from typing import Any, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.http_validation_error import HTTPValidationError
from ...models.message_accepted import MessageAccepted
from ...models.run_decision_in import RunDecisionIn
from ...types import Response


def _get_kwargs(
    run_id: str,
    *,
    body: RunDecisionIn,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": f"/v1/runs/{run_id}/human",
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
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
    body: RunDecisionIn,
) -> Response[Union[HTTPValidationError, MessageAccepted]]:
    """Post Run Decision

     Answer a pipeline run parked on an approval gate.

    The crew path for this is `POST /v1/conversations/{id}/message` — a
    pipeline has no conversation to hang a reply off, so the decision is
    addressed to the run itself. Everything below it is the same mechanism:
    the same `human_input` signal, the same `HumanMessage` payload, so the
    cross-run approval inbox (§16, post-v1) has one thing to build on.

    409, never a silent no-op, when the run is not parked: an approval that
    arrives after someone else answered, or after the gate timed out, must
    tell the caller so rather than accepting a decision that changed nothing.
    Two reviewers racing is the expected case, not an edge case.

    Engine API C2: the run row stays `awaiting_human` until the engine has
    processed the signal, so the status check alone let two racing reviewers
    both get a 202. Decisions on one run are now serialized by an advisory
    lock, and the first one's audit row claims the park (`park_seq`): a second
    decision on the same park is a 409 even before the engine catches up.

    Args:
        run_id (str):
        body (RunDecisionIn): One answer to a run parked for a person. `node_id` names the gate
            being
            answered — carried so a client that raced a resume is answering something
            it can still identify, and so the audit row says *what* was approved rather
            than only that something was.

            Both fields are optional because a run parks for two different reasons. A
            §6.8 approval gate wants a verdict, and `node_id` identifies which gate. A
            crew node's `request_human_input` (P4.10b) wants prose — the agent asked a
            question — and forcing an approve/reject onto it would hand the harness a
            decision dict where it is waiting for a reply string, which resumes the
            agent with nonsense. Omitting `decision` sends `message` through as a plain
            reply; the park's own event supplies the node id.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[HTTPValidationError, MessageAccepted]]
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
    body: RunDecisionIn,
) -> Optional[Union[HTTPValidationError, MessageAccepted]]:
    """Post Run Decision

     Answer a pipeline run parked on an approval gate.

    The crew path for this is `POST /v1/conversations/{id}/message` — a
    pipeline has no conversation to hang a reply off, so the decision is
    addressed to the run itself. Everything below it is the same mechanism:
    the same `human_input` signal, the same `HumanMessage` payload, so the
    cross-run approval inbox (§16, post-v1) has one thing to build on.

    409, never a silent no-op, when the run is not parked: an approval that
    arrives after someone else answered, or after the gate timed out, must
    tell the caller so rather than accepting a decision that changed nothing.
    Two reviewers racing is the expected case, not an edge case.

    Engine API C2: the run row stays `awaiting_human` until the engine has
    processed the signal, so the status check alone let two racing reviewers
    both get a 202. Decisions on one run are now serialized by an advisory
    lock, and the first one's audit row claims the park (`park_seq`): a second
    decision on the same park is a 409 even before the engine catches up.

    Args:
        run_id (str):
        body (RunDecisionIn): One answer to a run parked for a person. `node_id` names the gate
            being
            answered — carried so a client that raced a resume is answering something
            it can still identify, and so the audit row says *what* was approved rather
            than only that something was.

            Both fields are optional because a run parks for two different reasons. A
            §6.8 approval gate wants a verdict, and `node_id` identifies which gate. A
            crew node's `request_human_input` (P4.10b) wants prose — the agent asked a
            question — and forcing an approve/reject onto it would hand the harness a
            decision dict where it is waiting for a reply string, which resumes the
            agent with nonsense. Omitting `decision` sends `message` through as a plain
            reply; the park's own event supplies the node id.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[HTTPValidationError, MessageAccepted]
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
    body: RunDecisionIn,
) -> Response[Union[HTTPValidationError, MessageAccepted]]:
    """Post Run Decision

     Answer a pipeline run parked on an approval gate.

    The crew path for this is `POST /v1/conversations/{id}/message` — a
    pipeline has no conversation to hang a reply off, so the decision is
    addressed to the run itself. Everything below it is the same mechanism:
    the same `human_input` signal, the same `HumanMessage` payload, so the
    cross-run approval inbox (§16, post-v1) has one thing to build on.

    409, never a silent no-op, when the run is not parked: an approval that
    arrives after someone else answered, or after the gate timed out, must
    tell the caller so rather than accepting a decision that changed nothing.
    Two reviewers racing is the expected case, not an edge case.

    Engine API C2: the run row stays `awaiting_human` until the engine has
    processed the signal, so the status check alone let two racing reviewers
    both get a 202. Decisions on one run are now serialized by an advisory
    lock, and the first one's audit row claims the park (`park_seq`): a second
    decision on the same park is a 409 even before the engine catches up.

    Args:
        run_id (str):
        body (RunDecisionIn): One answer to a run parked for a person. `node_id` names the gate
            being
            answered — carried so a client that raced a resume is answering something
            it can still identify, and so the audit row says *what* was approved rather
            than only that something was.

            Both fields are optional because a run parks for two different reasons. A
            §6.8 approval gate wants a verdict, and `node_id` identifies which gate. A
            crew node's `request_human_input` (P4.10b) wants prose — the agent asked a
            question — and forcing an approve/reject onto it would hand the harness a
            decision dict where it is waiting for a reply string, which resumes the
            agent with nonsense. Omitting `decision` sends `message` through as a plain
            reply; the park's own event supplies the node id.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[HTTPValidationError, MessageAccepted]]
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
    body: RunDecisionIn,
) -> Optional[Union[HTTPValidationError, MessageAccepted]]:
    """Post Run Decision

     Answer a pipeline run parked on an approval gate.

    The crew path for this is `POST /v1/conversations/{id}/message` — a
    pipeline has no conversation to hang a reply off, so the decision is
    addressed to the run itself. Everything below it is the same mechanism:
    the same `human_input` signal, the same `HumanMessage` payload, so the
    cross-run approval inbox (§16, post-v1) has one thing to build on.

    409, never a silent no-op, when the run is not parked: an approval that
    arrives after someone else answered, or after the gate timed out, must
    tell the caller so rather than accepting a decision that changed nothing.
    Two reviewers racing is the expected case, not an edge case.

    Engine API C2: the run row stays `awaiting_human` until the engine has
    processed the signal, so the status check alone let two racing reviewers
    both get a 202. Decisions on one run are now serialized by an advisory
    lock, and the first one's audit row claims the park (`park_seq`): a second
    decision on the same park is a 409 even before the engine catches up.

    Args:
        run_id (str):
        body (RunDecisionIn): One answer to a run parked for a person. `node_id` names the gate
            being
            answered — carried so a client that raced a resume is answering something
            it can still identify, and so the audit row says *what* was approved rather
            than only that something was.

            Both fields are optional because a run parks for two different reasons. A
            §6.8 approval gate wants a verdict, and `node_id` identifies which gate. A
            crew node's `request_human_input` (P4.10b) wants prose — the agent asked a
            question — and forcing an approve/reject onto it would hand the harness a
            decision dict where it is waiting for a reply string, which resumes the
            agent with nonsense. Omitting `decision` sends `message` through as a plain
            reply; the park's own event supplies the node id.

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
            body=body,
        )
    ).parsed
