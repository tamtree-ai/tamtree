"""Flow tools: read, build (drafts only), validate, test, run, and publish.

Every write here lands in the **draft** and in Draft history, so it can be
undone and nothing goes live until someone publishes (rule 4). `flows_publish`
exists but needs `write:flows`, which the "Claude / MCP" key preset leaves off.
"""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from starlette.responses import Response
from tamtree_kernel import FlowDefinition

from tamtree_server.mcp.registry import Invocation, mcp_tool
from tamtree_server.studio import DraftRevisionPage
from tamtree_server.v1 import (
    FlowCreate,
    FlowOut,
    FlowPage,
    FlowPublishIn,
    FlowPublishOut,
    FlowUpdate,
    RunFlowIn,
    create_flow,
    list_flows,
    publish_flow_v1,
    run_flow,
    update_flow,
)
from tamtree_server.v1_authoring import (
    FlowDraftOut,
    FlowValidateIn,
    FlowValidateOut,
    NodePatchIn,
    NodePatchOut,
    TemplateInstallIn,
    TemplateInstallOut,
    TestRunIn,
    TestRunOut,
    get_flow_draft,
    install_template_v1,
    list_flow_drafts,
    patch_flow_node,
    restore_flow_draft,
    test_run_flow,
    validate_flow_v1,
)


class FlowsListIn(BaseModel):
    limit: int = Field(default=50, ge=1, le=200)
    cursor: str | None = None


@mcp_tool(
    "flows_list",
    route=("GET", "/v1/flows"),
    scope="read:workspace",
    input=FlowsListIn,
    output=FlowPage,
    read_only=True,
)
async def flows_list(inv: Invocation, args: FlowsListIn) -> FlowPage:
    """The workspace's flows: id, name, type and live version (0 = never
    published). Page with `cursor`."""
    return await list_flows(
        deps=inv.deps, authz=inv.request.state.authz, limit=args.limit, cursor=args.cursor
    )


class FlowIdIn(BaseModel):
    flow_id: str


@mcp_tool(
    "flows_get",
    route=("GET", "/v1/flows/{flow_id}/draft"),
    scope="read:workspace",
    input=FlowIdIn,
    output=FlowDraftOut,
    read_only=True,
)
async def flows_get(inv: Invocation, args: FlowIdIn) -> FlowDraftOut:
    """A flow's draft definition, the draft `revision_id` it is at (pass it as
    `base_revision_id` when you edit), and the live version number."""
    return await get_flow_draft(flow_id=args.flow_id, deps=inv.deps)


class DraftHistoryIn(BaseModel):
    flow_id: str
    limit: int = Field(default=20, ge=1, le=100)
    cursor: str | None = None


@mcp_tool(
    "flows_draft_history",
    route=("GET", "/v1/flows/{flow_id}/drafts"),
    scope="read:workspace",
    input=DraftHistoryIn,
    output=DraftRevisionPage,
    read_only=True,
)
async def flows_draft_history(inv: Invocation, args: DraftHistoryIn) -> DraftRevisionPage:
    """The draft's saved revisions, newest first, with who saved each and
    which were published. Restore one with `flows_restore_draft`."""
    return await list_flow_drafts(
        flow_id=args.flow_id,
        deps=inv.deps,
        context=inv.context,
        limit=args.limit,
        cursor=args.cursor,
    )


@mcp_tool(
    "flows_validate",
    route=("POST", "/v1/flows/validate"),
    scope="draft:flows",
    input=FlowValidateIn,
    output=FlowValidateOut,
    read_only=True,
)
async def flows_validate(inv: Invocation, args: FlowValidateIn) -> FlowValidateOut:
    """Check a whole flow definition the way a save would, without saving.
    Each issue names the node and field to fix. Validate before every save."""
    return await validate_flow_v1(body=args, deps=inv.deps)


class CreateDraftIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=200)
    definition: dict[str, Any] = Field(description="A complete FlowDefinition.")


@mcp_tool(
    "flows_create_draft",
    route=("POST", "/v1/flows"),
    scope="draft:flows",
    input=CreateDraftIn,
    output=FlowOut,
    read_only=False,
)
async def flows_create_draft(inv: Invocation, args: CreateDraftIn) -> FlowOut:
    """Create a new flow as a draft. Nothing is published; a person publishes
    it in the studio once it is tested."""
    body = FlowCreate(
        name=args.name,
        definition=FlowDefinition.model_validate(args.definition),
        publish=False,
    )
    return await create_flow(body=body, request=inv.request, deps=inv.deps, context=inv.context)


class UpdateDraftIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    flow_id: str
    base_revision_id: str | None = Field(
        description="The `revision_id` from `flows_get`; a stale one is refused."
    )
    definition: dict[str, Any] | None = Field(
        default=None, description="A complete replacement FlowDefinition."
    )
    name: str | None = None


@mcp_tool(
    "flows_update_draft",
    route=("PUT", "/v1/flows/{flow_id}"),
    scope="draft:flows",
    input=UpdateDraftIn,
    output=FlowOut,
    read_only=False,
    idempotent=True,
)
async def flows_update_draft(inv: Invocation, args: UpdateDraftIn) -> FlowOut:
    """Replace a flow's whole draft (and/or rename it). For a change to one
    node of an existing flow use `flows_update_node` instead — re-sending a
    large definition risks corrupting nodes you did not mean to touch."""
    body = FlowUpdate(
        name=args.name,
        definition=(
            FlowDefinition.model_validate(args.definition) if args.definition is not None else None
        ),
        base_revision_id=args.base_revision_id,
    )
    return await update_flow(
        flow_id=args.flow_id,
        body=body,
        deps=inv.deps,
        context=inv.context,
        authz=inv.request.state.authz,
    )


class UpdateNodeIn(NodePatchIn):
    flow_id: str
    node_id: str


@mcp_tool(
    "flows_update_node",
    route=("PATCH", "/v1/flows/{flow_id}/nodes/{node_id}"),
    scope="draft:flows",
    input=UpdateNodeIn,
    output=NodePatchOut,
    read_only=False,
)
async def flows_update_node(inv: Invocation, args: UpdateNodeIn) -> NodePatchOut:
    """Change one node of a flow's draft: `params_patch` merges into its params
    (objects merge key by key, `null` removes a key), plus optional `settings`,
    `credentials` (slot -> credential id) and `note`. The whole flow is
    validated and the edit is recorded in Draft history."""
    body = NodePatchIn(**args.model_dump(exclude={"flow_id", "node_id"}, exclude_unset=True))
    return await patch_flow_node(
        flow_id=args.flow_id,
        node_id=args.node_id,
        body=body,
        deps=inv.deps,
        context=inv.context,
    )


class RestoreDraftIn(BaseModel):
    flow_id: str
    revision_id: str


@mcp_tool(
    "flows_restore_draft",
    route=("POST", "/v1/flows/{flow_id}/drafts/{revision_id}/restore"),
    scope="draft:flows",
    input=RestoreDraftIn,
    output=FlowOut,
    read_only=False,
)
async def flows_restore_draft(inv: Invocation, args: RestoreDraftIn) -> FlowOut:
    """Put an earlier draft revision back. The restore is itself a revision,
    so it can be undone too."""
    return await restore_flow_draft(
        flow_id=args.flow_id, revision_id=args.revision_id, deps=inv.deps, context=inv.context
    )


@mcp_tool(
    "templates_install",
    route=("POST", "/v1/templates/install"),
    scope="draft:flows",
    input=TemplateInstallIn,
    output=TemplateInstallOut,
    read_only=False,
)
async def templates_install(inv: Invocation, args: TemplateInstallIn) -> TemplateInstallOut:
    """Install a template; its flows land as drafts. Bind every credential
    slot to an existing credential with `bindings: {slot: credential_id}` and
    every model slot with `models: {slot: profile_id}`. If a credential slot
    has nothing to bind, nothing is installed (`installed: false`) and each
    such slot comes back with a studio link: give the links to the person,
    then call again with the new credential ids."""
    return await install_template_v1(
        body=args, request=inv.request, deps=inv.deps, context=inv.context
    )


class TestRunToolIn(TestRunIn):
    flow_id: str


@mcp_tool(
    "flows_test_run",
    route=("POST", "/v1/flows/{flow_id}/test-run"),
    scope="run:flow",
    input=TestRunToolIn,
    output=TestRunOut,
    read_only=False,
    open_world=True,
)
async def flows_test_run(inv: Invocation, args: TestRunToolIn) -> TestRunOut:
    """Test-run the **draft**. A dry run by default: uploads, posts, HTTP
    writes and cloud renders build their request and skip the call unless
    named in `allow_side_effects`. `stop_after` ends the run at a step;
    `source_run_id` reuses an earlier run's outputs for steps that do not run.
    Returns the run id at once — follow it with `runs_get` / `runs_steps`."""
    body = TestRunIn(**args.model_dump(exclude={"flow_id"}))
    return await test_run_flow(
        flow_id=args.flow_id,
        deps=inv.deps,
        context=inv.context,
        authz=inv.request.state.authz,
        body=body,
    )


class RunIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    flow_id: str
    input: dict[str, Any] | None = Field(
        default=None, description="The trigger payload, e.g. {topic, description}."
    )
    metadata: dict[str, str] | None = None


class RunStartedOut(BaseModel):
    run_id: str
    status: str


@mcp_tool(
    "flows_run",
    route=("POST", "/v1/flows/{flow_id}/run"),
    scope="run:flow",
    input=RunIn,
    output=RunStartedOut,
    read_only=False,
    open_world=True,
)
async def flows_run(inv: Invocation, args: RunIn) -> RunStartedOut:
    """Start a run of the flow's **published** version (it costs what the flow
    costs). Returns the run id at once; a run can take minutes and wait days on
    an approval — follow it with `runs_get` and `approvals_list`."""
    detail = await run_flow(
        flow_id=args.flow_id,
        request=inv.request,
        response=Response(),
        deps=inv.deps,
        context=inv.context,
        body=RunFlowIn(input=args.input, metadata=args.metadata, wait=False),
    )
    return RunStartedOut(run_id=detail.run.id, status=detail.run.status)


class PublishIn(BaseModel):
    flow_id: str
    note: str | None = Field(default=None, max_length=2000)


@mcp_tool(
    "flows_publish",
    route=("POST", "/v1/flows/{flow_id}/publish"),
    scope="write:flows",
    input=PublishIn,
    output=FlowPublishOut,
    read_only=False,
    open_world=True,
)
async def flows_publish(inv: Invocation, args: PublishIn) -> FlowPublishOut:
    """Publish the draft as the new live version, through the workspace's
    promotion gate. Scheduled and triggered runs use it from then on."""
    return await publish_flow_v1(
        flow_id=args.flow_id,
        deps=inv.deps,
        context=inv.context,
        authz=inv.request.state.authz,
        body=FlowPublishIn(note=args.note),
    )
