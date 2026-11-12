"""Catalog tools: what can be built here (node types, credential types, templates)."""

from pydantic import BaseModel, Field

from tamtree_server.mcp.registry import Invocation, mcp_tool
from tamtree_server.v1 import NodeTypesOut, list_node_types
from tamtree_server.v1_authoring import (
    CredentialTypesOut,
    NodeTypeDetailOut,
    TemplatePageOut,
    get_node_type,
    list_credential_types_v1,
    list_templates_v1,
)


class SearchNodesIn(BaseModel):
    query: str = Field(
        default="",
        description="Words to match against node type, name, category and description. "
        "Empty lists every node type.",
    )


@mcp_tool(
    "catalog_search_nodes",
    route=("GET", "/v1/node-types"),
    scope="read:workspace",
    input=SearchNodesIn,
    output=NodeTypesOut,
    read_only=True,
)
async def catalog_search_nodes(inv: Invocation, args: SearchNodesIn) -> NodeTypesOut:
    """Search the node types installed in this workspace. Returns each type's
    name, version and one-line summary; read one with `catalog_get_node` before
    putting it in a flow."""
    return await list_node_types(deps=inv.deps, q=args.query or None)


class GetNodeIn(BaseModel):
    type: str = Field(description="The node type, e.g. `tamtree.llm_chat`.")


@mcp_tool(
    "catalog_get_node",
    route=("GET", "/v1/node-types/{node_type}"),
    scope="read:workspace",
    input=GetNodeIn,
    output=NodeTypeDetailOut,
    read_only=True,
)
async def catalog_get_node(inv: Invocation, args: GetNodeIn) -> NodeTypeDetailOut:
    """A node type's full manifest: its params (names, types, defaults,
    required), input and output ports, the credential it takes, and whether it
    has side effects (`side_effecting`)."""
    return await get_node_type(node_type=args.type, deps=inv.deps)


class NoArgs(BaseModel):
    pass


@mcp_tool(
    "catalog_list_credential_types",
    route=("GET", "/v1/credential-types"),
    scope="read:workspace",
    input=NoArgs,
    output=CredentialTypesOut,
    read_only=True,
)
async def catalog_list_credential_types(inv: Invocation, args: NoArgs) -> CredentialTypesOut:
    """The credential types this instance supports, with their field names and
    setup steps (never values)."""
    return await list_credential_types_v1(deps=inv.deps)


class TemplatesListIn(BaseModel):
    query: str = Field(default="", description="Words to match; empty lists every template.")


@mcp_tool(
    "templates_list",
    route=("GET", "/v1/templates"),
    scope="read:workspace",
    input=TemplatesListIn,
    output=TemplatePageOut,
    read_only=True,
)
async def templates_list(inv: Invocation, args: TemplatesListIn) -> TemplatePageOut:
    """Search the template catalog (bundled gallery, this workspace's published
    templates, enabled registry tiers). Install one with `templates_install`."""
    return await list_templates_v1(
        request=inv.request, deps=inv.deps, context=inv.context, q=args.query or None
    )
