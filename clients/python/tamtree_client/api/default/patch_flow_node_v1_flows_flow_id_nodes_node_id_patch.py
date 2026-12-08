from http import HTTPStatus
from typing import Any, Optional, Union

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.http_validation_error import HTTPValidationError
from ...models.node_patch_in import NodePatchIn
from ...models.node_patch_out import NodePatchOut
from ...types import Response


def _get_kwargs(
    flow_id: str,
    node_id: str,
    *,
    body: NodePatchIn,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "patch",
        "url": f"/v1/flows/{flow_id}/nodes/{node_id}",
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: Union[AuthenticatedClient, Client], response: httpx.Response
) -> Optional[Union[HTTPValidationError, NodePatchOut]]:
    if response.status_code == 200:
        response_200 = NodePatchOut.from_dict(response.json())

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
) -> Response[Union[HTTPValidationError, NodePatchOut]]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    flow_id: str,
    node_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
    body: NodePatchIn,
) -> Response[Union[HTTPValidationError, NodePatchOut]]:
    """Patch Flow Node

     Change one node of the draft without re-sending the rest of the flow —
    the safe edit for a large definition, where re-emitting every node risks
    corrupting the ones the caller never meant to touch. The whole resulting
    definition is validated, the edit lands in Draft history (restorable), and
    nothing goes live until someone publishes.

    Args:
        flow_id (str):
        node_id (str):
        body (NodePatchIn): One node's change, merged into the **draft** (RFC 7386 merge patch: an
            object merges key by key, anything else replaces, `null` removes). The
            node's `type` cannot change — delete and add it in the full definition.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[HTTPValidationError, NodePatchOut]]
    """

    kwargs = _get_kwargs(
        flow_id=flow_id,
        node_id=node_id,
        body=body,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    flow_id: str,
    node_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
    body: NodePatchIn,
) -> Optional[Union[HTTPValidationError, NodePatchOut]]:
    """Patch Flow Node

     Change one node of the draft without re-sending the rest of the flow —
    the safe edit for a large definition, where re-emitting every node risks
    corrupting the ones the caller never meant to touch. The whole resulting
    definition is validated, the edit lands in Draft history (restorable), and
    nothing goes live until someone publishes.

    Args:
        flow_id (str):
        node_id (str):
        body (NodePatchIn): One node's change, merged into the **draft** (RFC 7386 merge patch: an
            object merges key by key, anything else replaces, `null` removes). The
            node's `type` cannot change — delete and add it in the full definition.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[HTTPValidationError, NodePatchOut]
    """

    return sync_detailed(
        flow_id=flow_id,
        node_id=node_id,
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    flow_id: str,
    node_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
    body: NodePatchIn,
) -> Response[Union[HTTPValidationError, NodePatchOut]]:
    """Patch Flow Node

     Change one node of the draft without re-sending the rest of the flow —
    the safe edit for a large definition, where re-emitting every node risks
    corrupting the ones the caller never meant to touch. The whole resulting
    definition is validated, the edit lands in Draft history (restorable), and
    nothing goes live until someone publishes.

    Args:
        flow_id (str):
        node_id (str):
        body (NodePatchIn): One node's change, merged into the **draft** (RFC 7386 merge patch: an
            object merges key by key, anything else replaces, `null` removes). The
            node's `type` cannot change — delete and add it in the full definition.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Union[HTTPValidationError, NodePatchOut]]
    """

    kwargs = _get_kwargs(
        flow_id=flow_id,
        node_id=node_id,
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    flow_id: str,
    node_id: str,
    *,
    client: Union[AuthenticatedClient, Client],
    body: NodePatchIn,
) -> Optional[Union[HTTPValidationError, NodePatchOut]]:
    """Patch Flow Node

     Change one node of the draft without re-sending the rest of the flow —
    the safe edit for a large definition, where re-emitting every node risks
    corrupting the ones the caller never meant to touch. The whole resulting
    definition is validated, the edit lands in Draft history (restorable), and
    nothing goes live until someone publishes.

    Args:
        flow_id (str):
        node_id (str):
        body (NodePatchIn): One node's change, merged into the **draft** (RFC 7386 merge patch: an
            object merges key by key, anything else replaces, `null` removes). The
            node's `type` cannot change — delete and add it in the full definition.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Union[HTTPValidationError, NodePatchOut]
    """

    return (
        await asyncio_detailed(
            flow_id=flow_id,
            node_id=node_id,
            client=client,
            body=body,
        )
    ).parsed
