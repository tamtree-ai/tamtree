"""P9.3 studio RBAC — the role x endpoint authorization matrix (§7.1, WS7).

One central, reviewable matrix maps every `/api` route to the **minimum**
membership role that may call it (`viewer < editor < admin < owner`). The
default assignment (confirmed product decision, 2026-07-11):

- **viewer** — read-only: every GET (content, run traces, config listings;
  credential listings are already redacted).
- **editor** — builds and ships content: flows/agents/skills/personas/KBs/
  evals/proposals CRUD, test-run, publish/activate (the P7.5 promotion gate
  is the safety net), credentials + OAuth, crew conversations.
- **admin** — workspace configuration and administration: models, routing,
  guardrails, budgets, plugins, MCP servers (SEC-F4), eval judge/online
  config, GDPR erase, members/API keys/audit/workspace settings.
- **owner** — destructive workspace ops, admin management, and instance-wide
  declarations (the H11 plugin set). Where the distinction is *per-target*
  (e.g. only an owner may grant or revoke `admin`/`owner`) it is enforced
  in-handler and the route carries `admin` here; where it is blanket, the
  route carries `owner` and the matrix is the only gate.

Enforcement is a single dependency (`enforce_studio_authz`) attached to every
studio router at `create_app` assembly; it resolves the session, looks the
matched route up in the matrix, and 403s below-minimum roles. **Default
deny:** a route with no matrix entry is refused outright, and the generated
matrix test asserts the matrix and the mounted `/api` surface stay in exact
bijection — adding a route without classifying it fails CI, not review.

Handler-level rules layer on top and stay put: the P7.2 mandatory-policy
gate (owner/admin + audit) is stricter than this matrix's `editor` minimum
for `/api/policies` mutations.
"""

import logging
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request
from fastapi.routing import APIRoute
from tamtree_kernel import PluginRegistry
from tamtree_kernel.hooks import AuthorizationPolicy, Grants, WorkspaceContext

from tamtree_server.auth import require_workspace
from tamtree_server.permissions import CATALOGUE, ROLE_PERMISSIONS
from tamtree_server.v1 import ApiError

__all__ = [
    "RESOURCE_TYPES",
    "ROLE_ORDER",
    "STUDIO_AUTHZ_EXEMPT",
    "STUDIO_AUTHZ_MATRIX",
    "Authz",
    "ListScope",
    "ResourceRef",
    "ResourceType",
    "RoleTablePolicy",
    "enforce_studio_authz",
    "policy_of",
    "require_role",
    "resolve_grants",
    "role_at_least",
]

logger = logging.getLogger(__name__)

ROLE_ORDER: dict[str, int] = {"viewer": 0, "editor": 1, "admin": 2, "owner": 3}

_VIEWER = "viewer"
_EDITOR = "editor"
_ADMIN = "admin"
# Used where the rule is blanket rather than per-target — the per-target owner
# rules (who may grant `admin`, who may delete the workspace) stay in-handler
# on `admin` rows, because the matrix cannot see the target.
_OWNER = "owner"

# Routes deliberately outside the matrix — each has its own auth story:
# health is public and the auth surface manages the session itself (`/me`
# needs a session but no minimum role).
STUDIO_AUTHZ_EXEMPT: frozenset[tuple[str, str]] = frozenset(
    {
        ("GET", "/api/health"),
        ("POST", "/api/auth/register"),
        ("POST", "/api/auth/login"),
        ("POST", "/api/auth/logout"),
        ("GET", "/api/auth/me"),
        # Password change needs a session but no minimum role (any member may
        # rotate their own credential); it hand-audits per SEC-H1 (P9.5).
        ("POST", "/api/auth/password"),
        # Workspace list/switch: user-scoped auth surface — membership, not
        # current-workspace role, is the gate (a viewer must still list and
        # switch), so the role matrix is irrelevant. Both require a session and
        # enforce membership in-handler (WM3/WM8).
        ("GET", "/api/auth/workspaces"),
        ("POST", "/api/auth/workspaces/switch"),
        # Signed-in invite preview/accept: the invite (bound to the session
        # user's email), not any current-workspace role, is the gate — a viewer
        # can accept an invite to another workspace. Session required; the
        # uniform 410 hides whether an invite exists (WM7).
        ("POST", "/api/auth/invites/preview"),
        ("POST", "/api/auth/invites/accept"),
    }
)

# (METHOD, path_format) -> minimum role. Keep entries grouped by resource and
# alphabetical within the group, mirroring the route inventory.
STUDIO_AUTHZ_MATRIX: dict[tuple[str, str], str] = {
    # -- instance administration: the declared plugin set (H11, D-H8) ---------
    # The one surface whose subject is the *deployment* rather than the
    # workspace, which is why the write is the matrix's first `owner` row: an
    # admin configures this workspace, and declaring which code the whole
    # instance runs is a step past that. Not an in-handler rule like the
    # member-grant ones — nothing about it is per-target, so it belongs here
    # where it is reviewable. Reads stay admin (a rollout's state is operator
    # information, and seeing it is how an admin knows to ask an owner).
    # The router additionally refuses the hosted multi-tenant profile outright:
    # a tenant does not declare a shared image's contents (SEC-G1 corollary).
    ("GET", "/api/admin/plugin-set"): _ADMIN,
    ("POST", "/api/admin/plugin-set"): _OWNER,
    ("GET", "/api/admin/plugin-set/rollout"): _ADMIN,
    # -- agents (P-AGENTS) ----------------------------------------------------
    ("GET", "/api/agents"): _VIEWER,
    ("POST", "/api/agents"): _EDITOR,
    # one batched query set for the whole listing (task 6.5) — same footing
    # as the per-agent insights read below
    ("GET", "/api/agents/rollup"): _VIEWER,
    ("GET", "/api/agents/builtin-tools"): _VIEWER,
    ("DELETE", "/api/agents/{agent_id}"): _EDITOR,
    ("GET", "/api/agents/{agent_id}"): _VIEWER,
    ("PATCH", "/api/agents/{agent_id}"): _EDITOR,
    # read-only spend/activity rollup, same footing as /api/insights/summary
    # and /api/usage/summary (task 5.4; absorbs D-AI9's separate usage endpoint)
    ("GET", "/api/agents/{agent_id}/insights"): _VIEWER,
    # version history + restore-source read (task 3.1) — read-only, same
    # footing as insights; the actual restore write goes through the
    # existing PATCH above (IA3, one write path)
    ("GET", "/api/agents/{agent_id}/versions"): _VIEWER,
    ("GET", "/api/agents/{agent_id}/versions/{version}"): _VIEWER,
    # active-graph usage scan for the header subtitle/delete-confirm copy
    # (task 3.2)
    ("GET", "/api/agents/{agent_id}/usage"): _VIEWER,
    # -- embeddable widgets (P8.4, WS6) — content CRUD, so editor --
    ("GET", "/api/widgets"): _VIEWER,
    ("POST", "/api/widgets"): _EDITOR,
    ("GET", "/api/widgets/{widget_id}"): _VIEWER,
    ("PATCH", "/api/widgets/{widget_id}"): _EDITOR,
    ("DELETE", "/api/widgets/{widget_id}"): _EDITOR,
    # -- budgets + usage (P4.9) — spend is readable, limits are admin config --
    ("DELETE", "/api/budgets"): _ADMIN,
    ("GET", "/api/budgets"): _VIEWER,
    ("PUT", "/api/budgets"): _ADMIN,
    ("GET", "/api/usage/summary"): _VIEWER,
    # -- change proposals (P7.7) ----------------------------------------------
    ("GET", "/api/change-proposals"): _VIEWER,
    ("POST", "/api/change-proposals"): _EDITOR,
    ("GET", "/api/change-proposals/{proposal_id}"): _VIEWER,
    ("POST", "/api/change-proposals/{proposal_id}/apply"): _EDITOR,
    ("POST", "/api/change-proposals/{proposal_id}/dismiss"): _EDITOR,
    # -- studio conversations (P4.6 crew chat) --------------------------------
    ("POST", "/api/conversations"): _EDITOR,
    ("POST", "/api/conversations/{conversation_id}/message"): _EDITOR,
    # Answer delivery R1: retrying a failed turn is a new turn, like a message.
    ("POST", "/api/conversations/{conversation_id}/turns/{run_id}/retry"): _EDITOR,
    # Chat run grouping A7: reading a chat is reading its runs.
    ("GET", "/api/conversations/{conversation_id}"): _VIEWER,
    # -- workflow composer (§20.3) --------------------------------------------
    # `editor`, including the stream: a composer turn is part of an editing
    # session — it delivers a definition the client applies to the draft — so
    # tailing one is not the read-only act that `viewer` covers.
    ("POST", "/api/flows/{flow_id}/composer/message"): _EDITOR,
    ("POST", "/api/flows/{flow_id}/composer/agents"): _EDITOR,
    ("GET", "/api/flows/{flow_id}/composer/turns/{turn_id}/stream"): _EDITOR,
    # -- credentials (P5.2/P5.3) — listings are redacted (SEC-B3) -------------
    ("GET", "/api/credentials"): _VIEWER,
    ("POST", "/api/credentials"): _EDITOR,
    ("GET", "/api/credentials/types"): _VIEWER,
    ("DELETE", "/api/credentials/{credential_id}"): _EDITOR,
    ("PUT", "/api/credentials/{credential_id}"): _EDITOR,
    # §7 credential setup: a step's guidance is computed from the stored
    # (non-secret) fields, and the merge-write is a credential write.
    ("PATCH", "/api/credentials/{credential_id}/data"): _EDITOR,
    ("GET", "/api/credentials/{credential_id}/setup/{step_id}"): _EDITOR,
    # Decrypts to say which fields are stored; never returns a secret.
    ("GET", "/api/credentials/{credential_id}/fields"): _EDITOR,
    ("GET", "/api/credentials/{credential_id}/authorize"): _EDITOR,
    ("POST", "/api/credentials/{credential_id}/test"): _EDITOR,
    # The OAuth callback is a browser redirect riding the same session cookie
    # (the handler additionally validates the signed CSRF `state`, P5.3).
    ("GET", "/api/oauth/callback"): _EDITOR,
    # Legacy per-credential alias, kept for flows started before the stable URL.
    ("GET", "/api/oauth/callback/{credential_id}"): _EDITOR,
    # -- end users (P6.4) -----------------------------------------------------
    ("GET", "/api/end-users"): _VIEWER,
    ("POST", "/api/end-users"): _EDITOR,
    ("GET", "/api/end-users/{end_user_id}"): _VIEWER,
    ("POST", "/api/end-users/{end_user_id}/merge"): _EDITOR,
    # -- eval suites (P7.3-P7.6) — judge/online config is workspace config ----
    ("GET", "/api/eval-suites"): _VIEWER,
    # Step Workbench 2.5: a flow's own tests. Anyone who can edit the flow can
    # edit its test cases (O2).
    ("GET", "/api/flows/{flow_id}/eval-suites"): _VIEWER,
    ("POST", "/api/flows/{flow_id}/test-cases"): _EDITOR,
    # 6.2: draft pins become the flow's Default case (D12).
    ("POST", "/api/flows/{flow_id}/test-cases/default-from-pins"): _EDITOR,
    ("POST", "/api/flows/{flow_id}/test-cases/from-run/{run_id}"): _EDITOR,
    ("POST", "/api/eval-suites"): _EDITOR,
    ("GET", "/api/eval-suites/judge-profile"): _VIEWER,
    ("PUT", "/api/eval-suites/judge-profile"): _ADMIN,
    ("GET", "/api/eval-suites/online-config"): _VIEWER,
    ("PUT", "/api/eval-suites/online-config"): _ADMIN,
    ("DELETE", "/api/eval-suites/{suite_id}"): _EDITOR,
    ("GET", "/api/eval-suites/{suite_id}"): _VIEWER,
    ("PATCH", "/api/eval-suites/{suite_id}"): _EDITOR,
    ("GET", "/api/eval-suites/{suite_id}/cases"): _VIEWER,
    ("POST", "/api/eval-suites/{suite_id}/cases"): _EDITOR,
    ("POST", "/api/eval-suites/{suite_id}/cases/from-run/{run_id}"): _EDITOR,
    # flow-test-management E3-E5: cases as a YAML file, out and back in.
    ("GET", "/api/flows/{flow_id}/test-cases/template"): _VIEWER,
    ("GET", "/api/eval-suites/{suite_id}/export"): _VIEWER,
    ("POST", "/api/eval-suites/{suite_id}/import"): _EDITOR,
    ("DELETE", "/api/eval-suites/{suite_id}/cases/{case_id}"): _EDITOR,
    ("PATCH", "/api/eval-suites/{suite_id}/cases/{case_id}"): _EDITOR,
    ("POST", "/api/eval-suites/{suite_id}/run"): _EDITOR,
    ("GET", "/api/eval-suites/{suite_id}/runs"): _VIEWER,
    ("GET", "/api/eval-suites/{suite_id}/runs/{eval_run_id}"): _VIEWER,
    # -- feedback (P7.6) ------------------------------------------------------
    ("GET", "/api/feedback"): _VIEWER,
    # conversation-debugging L3: a builder's thumb and note on a turn.
    ("POST", "/api/runs/{run_id}/feedback"): _EDITOR,
    ("GET", "/api/runs/{run_id}/feedback"): _VIEWER,
    # conversation-debugging L1: try a crew turn on the draft.
    ("POST", "/api/runs/{run_id}/try-on-draft"): _EDITOR,
    ("GET", "/api/runs/{run_id}/tries"): _VIEWER,
    # -- flow organization: projects/folders/tags (P9.3, §8 OSS = no ACLs) ----
    ("GET", "/api/folders"): _VIEWER,
    ("POST", "/api/folders"): _EDITOR,
    ("DELETE", "/api/folders/{folder_id}"): _EDITOR,
    ("PATCH", "/api/folders/{folder_id}"): _EDITOR,
    ("GET", "/api/projects"): _VIEWER,
    ("POST", "/api/projects"): _EDITOR,
    ("DELETE", "/api/projects/{project_id}"): _EDITOR,
    ("PATCH", "/api/projects/{project_id}"): _EDITOR,
    ("GET", "/api/tags"): _VIEWER,
    ("POST", "/api/tags"): _EDITOR,
    ("DELETE", "/api/tags/{tag_id}"): _EDITOR,
    # -- flows (P2.6/P7.5/P9.1) -----------------------------------------------
    ("GET", "/api/flows"): _VIEWER,
    ("POST", "/api/flows"): _EDITOR,
    # one batched query set for the whole listing, same footing as agents/rollup
    ("GET", "/api/flows/rollup"): _VIEWER,
    ("DELETE", "/api/flows/{flow_id}"): _EDITOR,
    ("GET", "/api/flows/{flow_id}"): _VIEWER,
    ("POST", "/api/flows/{flow_id}/duplicate"): _EDITOR,
    ("PUT", "/api/flows/{flow_id}"): _EDITOR,
    ("POST", "/api/flows/{flow_id}/activate"): _EDITOR,
    ("POST", "/api/flows/{flow_id}/deactivate"): _EDITOR,
    ("GET", "/api/flows/{flow_id}/gates"): _VIEWER,
    ("DELETE", "/api/flows/{flow_id}/gates/{suite_id}"): _EDITOR,
    ("PUT", "/api/flows/{flow_id}/gates/{suite_id}"): _EDITOR,
    ("POST", "/api/flows/{flow_id}/publish"): _EDITOR,
    ("GET", "/api/flows/{flow_id}/publish-status"): _VIEWER,
    # trigger health carries a payload sample, which a viewer can already read
    # off any run's node output — read-only browsing, so the GET default holds
    # (P12.2 TR10e; the plan pencilled in editor)
    ("GET", "/api/flows/{flow_id}/triggers"): _VIEWER,
    # workspace-wide "needs attention" (triggers in error) — same sanitized
    # trigger_state health as the per-flow route, so the same viewer default
    ("GET", "/api/triggers/attention"): _VIEWER,
    # Digest (A11): the waiting keys of a digest trigger, and *Release now*.
    ("GET", "/api/triggers/{trigger_id}/digest"): _VIEWER,
    ("POST", "/api/triggers/{trigger_id}/digest/release"): _EDITOR,
    # The Add to Digest picker: the workspace's active digests.
    ("GET", "/api/digests"): _VIEWER,
    ("POST", "/api/flows/{flow_id}/test-run"): _EDITOR,
    # Step Workbench 1.2: what a test-run would do, without starting it. The
    # preflight of an editor action, so it sits on the action's rung.
    ("POST", "/api/flows/{flow_id}/run-plan"): _EDITOR,
    # Phase 9: model calls about one step, the same rung as code generation.
    ("POST", "/api/flows/{flow_id}/nodes/{node_id}/propose"): _EDITOR,
    ("POST", "/api/flows/{flow_id}/nodes/{node_id}/explain"): _EDITOR,
    # 3.1 live preview: the same visibility as the step contract's samples.
    ("POST", "/api/flows/{flow_id}/nodes/{node_id}/preview"): _VIEWER,
    # 1.6 Test step: executes the step (and may send, when confirmed), the
    # same rung as Run Code and a test-run.
    ("POST", "/api/flows/{flow_id}/nodes/{node_id}/test-step"): _EDITOR,
    # CN3 in-editor Run Code: executes tenant code, an editor action (TI-5).
    ("POST", "/api/flows/{flow_id}/nodes/{node_id}/test-code"): _EDITOR,
    # CN6 package status: what a step declared and whether it resolved. Read-only
    # and names no secrets, so it follows the viewer default like other status.
    ("GET", "/api/flows/{flow_id}/packages"): _VIEWER,
    # T3.3 resolved output contract: the shape a step emits, with sample values
    # off its last run. Exactly step-output visibility — the samples *are* step
    # output — so it sits on the same rung as the output drawer's read.
    ("GET", "/api/flows/{flow_id}/steps/{node_id}/contract"): _VIEWER,
    # T3.7 "listen for a test event". Arming mints a public URL that will
    # accept somebody's real payload, and stopping deletes it — both are edits
    # to what the workspace is exposing, so both are editor. Reading the caught
    # delivery is editor too, unusually for a GET: the payload is arbitrary
    # inbound data that has had no chance to be reviewed, and a viewer can see
    # step *output* without being handed whatever a stranger posted at a URL.
    ("POST", "/api/flows/{flow_id}/steps/{node_id}/webhook-capture"): _EDITOR,
    ("GET", "/api/flows/{flow_id}/steps/{node_id}/webhook-capture"): _EDITOR,
    ("DELETE", "/api/flows/{flow_id}/steps/{node_id}/webhook-capture"): _EDITOR,
    # Version clarity D1b: "Fetch sample now" makes a real request with the
    # trigger's credentials, so it is an editor's, like arming a capture.
    ("POST", "/api/flows/{flow_id}/steps/{node_id}/poll-sample"): _EDITOR,
    # CN7 AI codegen: spends the workspace's model budget and produces code for
    # a step the caller must be able to edit anyway.
    ("POST", "/api/flows/{flow_id}/nodes/{node_id}/generate-code"): _EDITOR,
    # T3.10 AI schema inference: editor for the same two reasons as codegen —
    # it spends the workspace's model budget, and its result is written into a
    # param only someone who can edit the step could apply.
    ("POST", "/api/flows/{flow_id}/nodes/{node_id}/infer-output-schema"): _EDITOR,
    # D-CN8 workspace egress policy: a security control. Admin-only in both
    # directions — reading it exposes the posture, widening it is a governance act.
    ("GET", "/api/code-egress-policy"): _ADMIN,
    ("PUT", "/api/code-egress-policy"): _ADMIN,
    ("DELETE", "/api/code-egress-policy"): _ADMIN,
    # D16 App Runtime: reading the tier is operational transparency — an editor
    # whose Code step just failed should be able to see that the runtime is
    # `provisioning` without filing a ticket. Asking for one spends money and
    # moves the workspace onto a different execution substrate, so it sits with
    # the other governance acts.
    ("GET", "/api/app-runtime"): _VIEWER,
    # §17.13 Cloud Functions and AWS role setup: each decrypts a stored
    # credential and acts in the customer's cloud (list their functions, name
    # their External ID), so they sit with the credential routes at `editor`,
    # not with the read-only GETs.
    ("GET", "/api/functions/list"): _EDITOR,
    # C3: calls the customer's function with a stored credential, like the list.
    ("POST", "/api/functions/describe"): _EDITOR,
    # sheet-records: reads a list with a stored connection, like the lookups above.
    ("POST", "/api/records/inspect"): _EDITOR,
    ("GET", "/api/functions/aws/setup"): _EDITOR,
    ("GET", "/api/credentials/{credential_id}/aws-setup"): _EDITOR,
    ("POST", "/api/app-runtime"): _ADMIN,
    ("PATCH", "/api/app-runtime"): _ADMIN,
    ("DELETE", "/api/app-runtime"): _ADMIN,
    # D16 batch 6 Apps. Publishing is an editor act: a version is a change to
    # code the workspace already decided to run, and the person iterating on it
    # is the developer — routing every publish through an admin would put the
    # approval on someone who is not reading the diff. Creating an App *is* the
    # decision to run a new deployable unit, and it is where a git binding (a
    # repository this workspace will execute from) is set, so it is a
    # governance act.
    ("GET", "/api/apps"): _VIEWER,
    ("POST", "/api/apps"): _ADMIN,
    ("GET", "/api/apps/{app_id}/versions"): _VIEWER,
    ("POST", "/api/apps/{app_id}/versions"): _EDITOR,
    # Same door, same decision: a sync publishes a version, it just reads the
    # bytes from the App's own repository instead of the request body.
    ("POST", "/api/apps/{app_id}/sync"): _EDITOR,
    ("PUT", "/api/flows/{flow_id}/organization"): _EDITOR,
    # export walks prompts/skills across the closure — an editor concern, not
    # read-only browsing (P9.4)
    ("GET", "/api/flows/{flow_id}/export"): _EDITOR,
    # B2: read-only, but editor-gated like the export it previews — a viewer
    # cannot publish, so previewing a publish tells them nothing they can act on.
    ("GET", "/api/flows/{flow_id}/publish-preview"): _EDITOR,
    ("GET", "/api/flows/{flow_id}/versions"): _VIEWER,
    ("GET", "/api/flows/{flow_id}/versions/{version}"): _VIEWER,
    ("GET", "/api/flows/{flow_id}/agent-drift"): _VIEWER,
    ("POST", "/api/flows/{flow_id}/versions/{version}/rollback"): _EDITOR,
    # Version clarity B1: restore a version into the draft (no publish) — a
    # draft edit, so the same footing as the draft-history restores.
    ("POST", "/api/flows/{flow_id}/versions/{version}/restore"): _EDITOR,
    # Version clarity D3a: delete versions with their runs — on the footing of
    # deleting the whole flow, which takes every version and run with it.
    ("POST", "/api/flows/{flow_id}/versions/delete"): _EDITOR,
    # Version clarity C2a: the edit lock. Only someone who may edit holds one;
    # a viewer reads the holder off `GET /flows/{id}`.
    # Version clarity D1a: a read in a POST's clothing (it carries the cron on
    # screen) — viewers see when a schedule runs too.
    ("POST", "/api/flows/{flow_id}/schedule-preview"): _VIEWER,
    ("POST", "/api/flows/{flow_id}/edit-lock"): _EDITOR,
    ("DELETE", "/api/flows/{flow_id}/edit-lock"): _EDITOR,
    ("POST", "/api/flows/{flow_id}/edit-lock/take-over"): _EDITOR,
    # Draft history: everyone who can see the flow sees its revisions (settled
    # 2026-10-23); a restore is a draft edit.
    ("GET", "/api/flows/{flow_id}/drafts"): _VIEWER,
    ("GET", "/api/flows/{flow_id}/drafts/{revision_id}"): _VIEWER,
    ("POST", "/api/flows/{flow_id}/drafts/{revision_id}/restore"): _EDITOR,
    ("POST", "/api/flows/{flow_id}/drafts/{revision_id}/restore-step"): _EDITOR,
    # -- guardrails (P7.1) — runtime safety config is admin -------------------
    ("GET", "/api/guardrails"): _VIEWER,
    ("GET", "/api/guardrails/judge-profile"): _VIEWER,
    ("PUT", "/api/guardrails/judge-profile"): _ADMIN,
    # Reading what the guardrails did is transparency, not configuration —
    # viewer, like every other read-only surface.
    ("GET", "/api/guardrails/stats"): _VIEWER,
    ("GET", "/api/guardrail-events"): _VIEWER,
    # OB2-T10: seeding a case from a catch creates workspace content (an eval
    # case), which is editor work — the same footing as the policy-preview
    # judge call and `POST /api/guardrails/summary`.
    ("POST", "/api/guardrail-events/{event_id}/eval-case"): _EDITOR,
    # OB2-T9: seeing which checks are firing more than they used to is the
    # same transparency; changing when that alert fires is safety config, so
    # it sits with the judge profile above.
    ("GET", "/api/guardrails/drift-alerts"): _VIEWER,
    ("GET", "/api/guardrails/drift-config"): _VIEWER,
    ("PUT", "/api/guardrails/drift-config"): _ADMIN,
    # D1: reading the cached summary is transparency (viewer); writing one
    # costs a model call and an audit row but changes no safety config, same
    # footing as the policy-preview judge call below (editor).
    ("GET", "/api/guardrails/summary"): _VIEWER,
    ("POST", "/api/guardrails/summary"): _EDITOR,
    ("DELETE", "/api/guardrails/{detector}"): _ADMIN,
    ("PUT", "/api/guardrails/{detector}"): _ADMIN,
    # -- insights (P9.5) — read-only spend/quality/activity rollup -----------
    ("GET", "/api/insights/summary"): _VIEWER,
    # Step Workbench 3.2: the editor baselines, same rung as the dashboard.
    ("GET", "/api/insights/editor"): _VIEWER,
    # -- API keys (P9.3, SEC-A5) — key material is workspace administration ---
    ("GET", "/api/keys"): _ADMIN,
    ("POST", "/api/keys"): _ADMIN,
    ("DELETE", "/api/keys/{key_id}"): _ADMIN,
    # -- knowledge bases (P6.1/P6.7) -------------------------------------------
    ("GET", "/api/knowledge-bases"): _VIEWER,
    ("POST", "/api/knowledge-bases"): _EDITOR,
    ("DELETE", "/api/knowledge-bases/{kb_id}"): _EDITOR,
    ("GET", "/api/knowledge-bases/{kb_id}"): _VIEWER,
    ("PATCH", "/api/knowledge-bases/{kb_id}"): _EDITOR,
    ("POST", "/api/knowledge-bases/{kb_id}/publish"): _EDITOR,
    ("GET", "/api/knowledge-bases/{kb_id}/documents"): _VIEWER,
    # P4.2: what the KB can be filtered on. Viewer, matching search — describing
    # the shape of what is stored is not more sensitive than searching it.
    ("GET", "/api/knowledge-bases/{kb_id}/metadata-keys"): _VIEWER,
    # P9.3: which pipelines fed this KB and what they wrote. Viewer for the same
    # reason the documents list is — it describes what is already in the base,
    # and it is the answer to "why is this document here", which the people
    # asking are as often readers as editors.
    ("GET", "/api/knowledge-bases/{kb_id}/indexing-runs"): _VIEWER,
    ("POST", "/api/knowledge-bases/{kb_id}/documents"): _EDITOR,
    ("DELETE", "/api/knowledge-bases/{kb_id}/documents/{document_id}"): _EDITOR,
    ("PATCH", "/api/knowledge-bases/{kb_id}/documents/{document_id}"): _EDITOR,
    # P4.1: only reads, but it is the add-document flow's first step and it makes
    # the server fetch a caller-supplied URL — editor, for both reasons.
    ("POST", "/api/knowledge-bases/{kb_id}/documents/preview"): _EDITOR,
    ("POST", "/api/knowledge-bases/{kb_id}/documents/{document_id}/reingest"): _EDITOR,
    ("POST", "/api/knowledge-bases/{kb_id}/reindex"): _EDITOR,
    # P6.4 "Sync now": editor, like reindex. It starts ingests and can spend
    # on embeddings, so it is a write however cheap an unchanged run turns out.
    ("POST", "/api/knowledge-bases/{kb_id}/sync"): _EDITOR,
    # P8.1 (D-K12) bring-your-own vector stores. Listing is viewer — a connection
    # holds no secret (the credential is a reference into the §7 store), and
    # anyone who may see which knowledge bases exist may see where they are
    # stored. Writing is editor: it points a KB's vectors at an endpoint.
    ("GET", "/api/vector-store-connections"): _VIEWER,
    ("POST", "/api/vector-store-connections"): _EDITOR,
    ("PATCH", "/api/vector-store-connections/{connection_id}"): _EDITOR,
    ("DELETE", "/api/vector-store-connections/{connection_id}"): _EDITOR,
    # B5: a probe reads nothing private and changes nothing, so viewers may ask.
    ("POST", "/api/vector-store-connections/{connection_id}/health"): _VIEWER,
    # P6.4 "Sync now": editor, like reindex. It starts ingests and can spend
    # on embeddings, so it is a write however cheap an unchanged run turns out.
    # P1.2 playground: POST because a query with filters does not belong in a
    # URL, but it *reads* — it writes nothing and spends only an embedding of
    # the query. Viewer, matching `GET /{kb_id}/documents`: anyone who may read
    # what the KB contains may ask it a question. Making it editor would put
    # "check what the agent will actually find" out of reach of exactly the
    # people who need to check it.
    ("POST", "/api/knowledge-bases/{kb_id}/search"): _VIEWER,
    ("POST", "/api/knowledge-bases/{kb_id}/health"): _VIEWER,
    # G1: drafting a starter golden set writes nothing, but it spends a model
    # call per passage — editor, like the other actions that cost money.
    ("POST", "/api/knowledge-bases/{kb_id}/golden-set"): _EDITOR,
    # -- asset library (P14) — workspace binary content, an editor surface -----
    ("GET", "/api/assets"): _VIEWER,
    ("POST", "/api/assets"): _EDITOR,
    ("GET", "/api/assets/groups"): _VIEWER,
    ("GET", "/api/assets/facets"): _VIEWER,
    ("GET", "/api/assets/folders"): _VIEWER,
    ("GET", "/api/assets/trash"): _VIEWER,
    ("GET", "/api/assets/retention"): _VIEWER,
    ("PUT", "/api/assets/retention"): _ADMIN,
    ("GET", "/api/assets/delete-impact"): _VIEWER,
    ("POST", "/api/assets/bulk-delete"): _EDITOR,
    ("POST", "/api/assets/trash/empty"): _EDITOR,
    ("POST", "/api/assets/{asset_id}/restore"): _EDITOR,
    ("GET", "/api/assets/{asset_id}"): _VIEWER,
    ("GET", "/api/assets/{asset_id}/content"): _VIEWER,
    ("PATCH", "/api/assets/{asset_id}"): _EDITOR,
    ("DELETE", "/api/assets/{asset_id}"): _EDITOR,
    # -- MCP servers (P5.5) — supply-chain controls are admin (SEC-F4) --------
    ("GET", "/api/mcp-servers"): _VIEWER,
    ("GET", "/api/mcp-servers/rollup"): _VIEWER,
    ("GET", "/api/mcp-servers/{server_id}"): _VIEWER,
    ("GET", "/api/mcp-servers/{server_id}/usage"): _VIEWER,
    ("POST", "/api/mcp-servers"): _ADMIN,
    ("PATCH", "/api/mcp-servers/{server_id}"): _ADMIN,
    ("DELETE", "/api/mcp-servers/{server_id}"): _ADMIN,
    ("POST", "/api/mcp-servers/{server_id}/approve"): _ADMIN,
    ("POST", "/api/mcp-servers/{server_id}/sync"): _ADMIN,
    # -- memories (P6.5) ------------------------------------------------------
    ("GET", "/api/memories"): _VIEWER,
    ("DELETE", "/api/memories/{memory_id}"): _EDITOR,
    ("GET", "/api/memories/{memory_id}"): _VIEWER,
    ("PATCH", "/api/memories/{memory_id}"): _EDITOR,
    # -- model collections (WS3 §5) — workspace config ------------------------
    ("GET", "/api/model-collections"): _VIEWER,
    ("POST", "/api/model-collections"): _ADMIN,
    ("DELETE", "/api/model-collections/{collection_id}"): _ADMIN,
    ("PATCH", "/api/model-collections/{collection_id}"): _ADMIN,
    ("PUT", "/api/model-collections/{collection_id}/members"): _ADMIN,
    # -- model profiles + pricing (P4.1) — workspace config --------------------
    ("GET", "/api/models"): _VIEWER,
    ("POST", "/api/models"): _ADMIN,
    ("GET", "/api/models/pricing"): _VIEWER,
    # T15: which models this workspace ran that nothing could price. Viewer,
    # like the spend figures it explains — a reader who can see "6 calls could
    # not be priced" can see which six.
    ("GET", "/api/models/pricing/unpriced"): _VIEWER,
    ("POST", "/api/models/pricing"): _ADMIN,
    ("PUT", "/api/models/pricing/{pricing_id}"): _ADMIN,
    ("DELETE", "/api/models/pricing/{pricing_id}"): _ADMIN,
    ("DELETE", "/api/models/{profile_id}"): _ADMIN,
    ("PUT", "/api/models/{profile_id}"): _ADMIN,
    ("POST", "/api/models/{profile_id}/test"): _ADMIN,
    # -- node manifests (P2.2) ------------------------------------------------
    ("GET", "/api/node-types"): _VIEWER,
    # -- personas (P4.7) ------------------------------------------------------
    ("GET", "/api/personas"): _VIEWER,
    ("POST", "/api/personas"): _EDITOR,
    ("DELETE", "/api/personas/{persona_id}"): _EDITOR,
    ("PATCH", "/api/personas/{persona_id}"): _EDITOR,
    # -- plugins (P5.7) — enable/disable is workspace config ------------------
    ("GET", "/api/plugins"): _VIEWER,
    ("PATCH", "/api/plugins/{plugin_name}"): _ADMIN,
    # -- policies (P4.7/P7.2) — the mandatory-policy gate stays in-handler ----
    ("GET", "/api/policies"): _VIEWER,
    ("POST", "/api/policies"): _EDITOR,
    ("POST", "/api/policies/preview"): _EDITOR,
    ("DELETE", "/api/policies/{policy_id}"): _EDITOR,
    ("PATCH", "/api/policies/{policy_id}"): _EDITOR,
    ("GET", "/api/policies/{policy_id}/versions"): _VIEWER,
    ("GET", "/api/policies/{policy_id}/versions/{version}"): _VIEWER,
    # -- privacy (P6.8 GDPR erase) ---------------------------------------------
    ("POST", "/api/privacy/erase/{end_user_id}"): _ADMIN,
    # -- observability (OB-T4) --------------------------------------------------
    # Status and config are read-only facts about the workspace; changing them
    # is admin work — turning prompt capture on changes who can read what.
    ("GET", "/api/observability/status"): _VIEWER,
    ("GET", "/api/observability/config"): _VIEWER,
    ("PUT", "/api/observability/config"): _ADMIN,
    ("POST", "/api/observability/test-trace"): _ADMIN,
    # -- workspace trace connectors (OB2-T11) -----------------------------------
    # Admin on *every* verb including the reads, unlike the config above: a
    # connector names a third party this workspace's traces are sent to, and the
    # listing carries the endpoint host and the id of the credential behind it.
    # That is egress configuration (OB2-D6), not a fact about the workspace, so
    # viewers do not see it at all.
    ("GET", "/api/observability/presets"): _ADMIN,
    ("GET", "/api/observability/connectors"): _ADMIN,
    ("GET", "/api/observability/connectors/health"): _ADMIN,
    ("POST", "/api/observability/connectors"): _ADMIN,
    ("POST", "/api/observability/connectors/{connector_id}/test"): _ADMIN,
    ("PATCH", "/api/observability/connectors/{connector_id}"): _ADMIN,
    ("DELETE", "/api/observability/connectors/{connector_id}"): _ADMIN,
    # OB2-T14, and the one read here that is *not* admin-only: a deep link is
    # attached to a run the caller can already open, and carries neither a
    # credential nor the OTLP endpoint — only the address of a page in a tool
    # this workspace chose. Whoever may read the trace may follow it.
    ("GET", "/api/observability/runs/{run_id}/trace-links"): _VIEWER,
    # -- runs (P2.7) ------------------------------------------------------------
    ("GET", "/api/runs"): _VIEWER,
    # Chat run grouping A2: the same list with each conversation folded into a row.
    ("GET", "/api/runs/grouped"): _VIEWER,
    ("GET", "/api/runs/{run_id}"): _VIEWER,
    # OB-T1: the persisted trace reads like the step list it belongs to.
    ("GET", "/api/runs/{run_id}/events"): _VIEWER,
    # OB-T2/OB-D2: prompt visibility equals step-output visibility.
    ("GET", "/api/runs/{run_id}/events/{seq}/payload"): _VIEWER,
    ("GET", "/api/runs/{run_id}/nodes/{node_id}/output"): _VIEWER,
    # V4.3: what an approval gate showed its reviewer is a step's output by
    # another name — the same visibility, even though deciding needs an editor.
    ("GET", "/api/runs/{run_id}/approval-attachments/{binary_id}"): _VIEWER,
    ("GET", "/api/runs/{run_id}/definition"): _VIEWER,
    ("GET", "/api/runs/{run_id}/output"): _VIEWER,
    # Approving is an operational act on a run, not a config change: the same
    # rung as answering a crew's chat, and for the same reason — a viewer reads
    # what happened, an editor decides what happens next.
    ("POST", "/api/runs/{run_id}/human"): _EDITOR,
    # Same rung as approving: stopping a run is an operational act a viewer
    # does not get to take.
    ("POST", "/api/runs/{run_id}/cancel"): _EDITOR,
    ("GET", "/api/runs/{run_id}/steps"): _VIEWER,
    ("GET", "/api/runs/{run_id}/stream"): _VIEWER,
    # -- skills (P4.8) ----------------------------------------------------------
    ("GET", "/api/skills"): _VIEWER,
    ("POST", "/api/skills"): _EDITOR,
    ("POST", "/api/skills/import-source"): _EDITOR,
    ("DELETE", "/api/skills/{skill_id}"): _EDITOR,
    ("PATCH", "/api/skills/{skill_id}"): _EDITOR,
    # Drafting with a model spends the workspace's model budget and produces
    # content headed for the editor — an editor's job, even though neither route
    # writes a row.
    ("POST", "/api/skills/generate"): _EDITOR,
    ("POST", "/api/skills/refine"): _EDITOR,
    # History is read-only reference material — a viewer may see what a skill
    # used to say; putting an old version back is an edit.
    ("GET", "/api/skills/{skill_id}/versions"): _VIEWER,
    ("GET", "/api/skills/{skill_id}/versions/{version}"): _VIEWER,
    ("POST", "/api/skills/{skill_id}/versions/{version}/restore"): _EDITOR,
    # Checking and previewing an upstream update read; importing one writes a
    # new version. All three make a network call on the user's behalf, so none
    # of them is open to a viewer's page load by accident.
    ("POST", "/api/skills/{skill_id}/check-upstream"): _EDITOR,
    ("POST", "/api/skills/{skill_id}/preview-update"): _EDITOR,
    ("POST", "/api/skills/{skill_id}/import-update"): _EDITOR,
    # -- templates (P9.4) — import creates drafts, an editor concern ----------
    ("GET", "/api/templates/gallery"): _VIEWER,
    ("POST", "/api/templates/import"): _EDITOR,
    ("POST", "/api/templates/inspect"): _EDITOR,
    # -- catalog (templates-page A3) — read-only, so viewer like the gallery --
    ("GET", "/api/templates/catalog"): _VIEWER,
    ("GET", "/api/templates/{source}/{name}"): _VIEWER,
    # -- template provenance (A1-A4) — read-only, so viewer like every other GET
    # -- workspace catalog (templates-page B1) — publishing is an editor act,
    #    and the row-level "publisher or admin" rule is enforced in-handler ---
    ("POST", "/api/templates/publish"): _EDITOR,
    ("DELETE", "/api/templates/workspace/{template_id}"): _EDITOR,
    ("GET", "/api/templates/installs"): _VIEWER,
    ("GET", "/api/templates/installs/{install_id}"): _VIEWER,
    ("GET", "/api/templates/origin/{kind}/{resource_id}"): _VIEWER,
    # -- community catalog (templates-page C1) — the read is viewer because the
    #    catalog page renders a different empty state when the tiers are off
    #    than when they are merely empty, so every member must be able to ask.
    #    The write is `admin` per §01 §6: turning it on is what decides this
    #    workspace talks to a third party at all, and the URL override decides
    #    *which* third party. Audited on both outcomes.
    ("GET", "/api/templates/registry"): _VIEWER,
    ("PUT", "/api/templates/registry"): _ADMIN,
    # -- tools (P5.5) — `side_effecting`/egress flips are admin (SEC-F4) -------
    ("GET", "/api/tools"): _VIEWER,
    ("PATCH", "/api/tools/{tool_id}"): _ADMIN,
    ("POST", "/api/tools/{tool_id}/test"): _EDITOR,
    # -- vector stores (P6.3) ----------------------------------------------------
    # -- extensions (G9, §17.8) — listing matches /api/vector-stores. A probe
    # opens a connection using a workspace credential, so it is admin. ---------
    ("GET", "/api/extensions"): _VIEWER,
    # B5: a read-only inventory of what `tamtree new` can scaffold — §17.8's
    # capability matrix and the command strings that go with it. No workspace
    # data, no secret, and nothing an operator has to be trusted to see: the same
    # answers are in the public docs. Viewer, like the listing above.
    ("GET", "/api/extensions/scaffolds"): _VIEWER,
    ("POST", "/api/extensions/{family}/{name}/probe"): _ADMIN,
    # §17.2: the brand icon a plugin bundles. Viewer, like the listing it draws
    # beside — it is a logo an installed plugin shipped, carries no workspace
    # data and no secret, and anyone who can see the palette can already see the
    # extension's name and description next to it.
    ("GET", "/api/extensions/{family}/{name}/icon"): _VIEWER,
    # H5: filling a dropdown is part of *configuring* a source, and the save it
    # feeds — `POST /api/knowledge-bases/{kb_id}/documents` — is editor. Admin
    # here would leave an editor staring at a required field they could populate
    # only by typing an opaque id, which is the state this endpoint exists to
    # end. Unlike the probe it returns no vendor data, only the value/label pairs
    # of a list the editor is about to choose from — and reingest already spends
    # the same credential at editor level.
    ("POST", "/api/extensions/{family}/{name}/options/{param}"): _EDITOR,
    # -- workspace administration (P9.3) — owner rules enforced in-handler ----
    ("GET", "/api/audit"): _ADMIN,
    ("GET", "/api/workspaces"): _VIEWER,
    ("PATCH", "/api/workspaces"): _ADMIN,
    # WM4/WM5: any member may create a workspace (the instance setting is the
    # gate, not the role) or leave one they belong to (self-service; removing
    # *others* stays the admin DELETE members route).
    ("POST", "/api/workspaces"): _VIEWER,
    ("POST", "/api/workspaces/leave"): _VIEWER,
    # WM9: delete is admin in the matrix, then owner-only + typed-name confirm
    # in-handler (the invite-creation precedent for owner rules the matrix can't
    # express).
    ("DELETE", "/api/workspaces"): _ADMIN,
    ("GET", "/api/workspaces/invites"): _ADMIN,
    ("POST", "/api/workspaces/invites"): _ADMIN,
    ("DELETE", "/api/workspaces/invites/{invite_id}"): _ADMIN,
    ("GET", "/api/workspaces/members"): _ADMIN,
    ("POST", "/api/workspaces/members"): _ADMIN,
    ("DELETE", "/api/workspaces/members/{user_id}"): _ADMIN,
    ("PATCH", "/api/workspaces/members/{user_id}"): _ADMIN,
}


def role_at_least(role: str | None, minimum: str) -> bool:
    """True when `role` meets `minimum` on the viewer<editor<admin<owner ladder.
    Unknown or missing roles never pass (default deny)."""
    if role is None:
        return False
    level = ROLE_ORDER.get(role)
    required = ROLE_ORDER.get(minimum)
    return level is not None and required is not None and level >= required


def require_role(ctx: WorkspaceContext, minimum: str) -> None:
    """In-handler gate for rules finer than the route matrix (e.g. owner-only
    member-role grants). Raises the §11.1 403 envelope below `minimum`."""
    if not role_at_least(ctx.role, minimum):
        raise ApiError(403, "forbidden", f"This action requires the {minimum} role")


async def enforce_studio_authz(
    request: Request,
    ctx: Annotated[WorkspaceContext, Depends(require_workspace)],
) -> WorkspaceContext:
    """The matrix gate, attached to every studio router in `create_app`.

    Looks the matched route up in `STUDIO_AUTHZ_MATRIX` and 403s a session
    role below the route's minimum. A mounted `/api` route missing from the
    matrix is denied outright (default deny) — the matrix test keeps that
    unreachable in a green build.
    """
    route = request.scope.get("route")
    if not isinstance(route, APIRoute):  # pragma: no cover - routing always sets it
        raise ApiError(403, "forbidden", "Unresolvable route")
    key = (request.method, route.path_format)
    minimum = STUDIO_AUTHZ_MATRIX.get(key)
    if minimum is None:
        request.state.authz_denied = True  # the P9.5 audit sweep records the attempt
        raise ApiError(403, "forbidden", "This route is not registered in the authorization matrix")
    if not role_at_least(ctx.role, minimum):
        request.state.authz_denied = True
        raise ApiError(403, "forbidden", f"This action requires the {minimum} role")
    return ctx


# -- authz-framework A2: grants and their evaluation ---------------------------
#
# The policy (a hook) says what a member holds; everything below decides from
# that. Nothing calls this yet: A3 moves the route gates onto it.


class RoleTablePolicy:
    """The OSS policy: a member holds their fixed role's permissions on the
    whole workspace. No I/O, and grants never vary by project."""

    resource_scoped = False

    async def grants(self, workspace_id: str, user_id: str, role: str | None) -> Grants:
        return Grants(workspace=ROLE_PERMISSIONS.get(role or "", frozenset()))


_ROLE_TABLE_POLICY = RoleTablePolicy()


def policy_of(registry: PluginRegistry | None) -> AuthorizationPolicy:
    """The registered policy, or the fixed-role table when none is."""
    policy = registry.authorization_policy() if registry is not None else None
    return policy if policy is not None else _ROLE_TABLE_POLICY


_UNKNOWN_LOGGED: set[str] = set()


def _known(names: frozenset[str], where: str) -> frozenset[str]:
    unknown = names - CATALOGUE.keys()
    for name in sorted(unknown - _UNKNOWN_LOGGED):
        _UNKNOWN_LOGGED.add(name)
        logger.warning(
            "authorization policy granted unknown permission %r (%s); ignored", name, where
        )
    return names - unknown if unknown else names


def _sanitize(grants: Grants) -> Grants:
    """Drop names the catalogue does not know, `workspace`-kind names from
    project sets (R2), and project entries left empty."""
    workspace = _known(frozenset(grants.workspace), "workspace")
    by_project: dict[str, frozenset[str]] = {}
    for project_id, names in grants.by_project.items():
        kept = frozenset(
            name
            for name in _known(frozenset(names), "project")
            if CATALOGUE[name].kind == "project"
        )
        if kept:
            by_project[str(project_id)] = kept
    return Grants(workspace=workspace, by_project=by_project)


async def resolve_grants(
    policy: AuthorizationPolicy, workspace_id: str, user_id: str, role: str | None
) -> Grants:
    """The one way to ask a policy: call it, then sanitize. A policy that
    raises, or returns something other than `Grants`, fails the request with
    503 (R6): never a silent fallback to a wider or narrower answer."""
    try:
        grants = await policy.grants(workspace_id, user_id, role)
    except Exception:
        logger.exception("authorization policy failed for workspace %s", workspace_id)
        raise ApiError(
            503, "authz_unavailable", "Access control is unavailable; try again shortly"
        ) from None
    if not isinstance(grants, Grants):
        logger.error("authorization policy returned %s, not Grants", type(grants).__name__)
        raise ApiError(503, "authz_unavailable", "Access control is unavailable; try again shortly")
    return _sanitize(grants)


@dataclass(frozen=True)
class ResourceType:
    name: str
    #: The permission that makes a resource of this type visible.
    read: str
    #: SQL returning `project_id` for `:id`; `None` for a shared type.
    project_sql: str | None = None

    @property
    def project_bearing(self) -> bool:
        return self.project_sql is not None


#: Every resource type a route can address. Filled in A5 from `03-catalogue.md`;
#: empty in phase 1, where `resource_scoped` is false and nothing reads it.
RESOURCE_TYPES: dict[str, ResourceType] = {}


@dataclass(frozen=True)
class ResourceRef:
    type: str  # a key of RESOURCE_TYPES
    id: str
    project_id: str | None  # None: not in a project


@dataclass(frozen=True)
class ListScope:
    """What a listing may return. Built only by `Authz.list_scope`."""

    all: bool
    project_ids: tuple[str, ...]


@dataclass(frozen=True)
class Authz:
    """One principal's grants in one workspace, and the only place access is
    decided from them. `grants` must come from `resolve_grants`."""

    ctx: WorkspaceContext
    grants: Grants
    resource_scoped: bool
    request: Request | None = None
    resource_types: Mapping[str, ResourceType] | None = None

    def _types(self) -> Mapping[str, ResourceType]:
        return RESOURCE_TYPES if self.resource_types is None else self.resource_types

    def wide(self, permission: str) -> bool:
        """Held on the whole workspace."""
        return permission in CATALOGUE and permission in self.grants.workspace

    def can(self, permission: str) -> bool:
        """Held anywhere: workspace-wide, or (project kind) on some project."""
        perm = CATALOGUE.get(permission)
        if perm is None:
            return False
        if permission in self.grants.workspace:
            return True
        return perm.kind == "project" and any(
            permission in names for names in self.grants.by_project.values()
        )

    def can_on(self, permission: str, ref: ResourceRef) -> bool:
        """Held for this target. An unknown resource type is refused."""
        perm = CATALOGUE.get(permission)
        if perm is None:
            return False
        if permission in self.grants.workspace:
            return True
        if perm.kind == "workspace":
            return False
        rtype = self._types().get(ref.type)
        if rtype is None:
            return False
        if not rtype.project_bearing:
            return self.can(permission)
        if ref.project_id is None:
            return False
        return permission in self.grants.by_project.get(ref.project_id, frozenset())

    def list_scope(self, permission: str) -> ListScope:
        if self.wide(permission):
            return ListScope(all=True, project_ids=())
        if permission not in CATALOGUE or CATALOGUE[permission].kind != "project":
            return ListScope(all=False, project_ids=())
        held = sorted(p for p, names in self.grants.by_project.items() if permission in names)
        return ListScope(all=False, project_ids=tuple(held))

    def _deny(self, status: int, code: str, message: str) -> ApiError:
        if self.request is not None:
            self.request.state.authz_denied = True  # the P9.5 audit sweep records it
        return ApiError(status, code, message)

    def require(self, permission: str, ref: ResourceRef | None = None) -> None:
        """Raise unless `permission` is held (for `ref`, when given). A target
        the principal cannot even read answers 404, so its existence does not
        leak; one they can read but not act on answers 403 (R6)."""
        if ref is None:
            if self.can(permission):
                return
            raise self._deny(
                403, "forbidden", f"This action requires the '{permission}' permission"
            )
        if self.can_on(permission, ref):
            return
        rtype = self._types().get(ref.type)
        if rtype is None or not self.can_on(rtype.read, ref):
            raise self._deny(404, "not_found", f"{ref.type} {ref.id} not found")
        raise self._deny(403, "forbidden", f"This action requires the '{permission}' permission")
