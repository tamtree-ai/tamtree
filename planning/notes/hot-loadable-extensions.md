# Restart-free extensions: applying a plugin without bouncing the service

**Status:** research / design options. No code exists for this. Nothing here is
decided; §8 is the recommendation, §9 the open questions.

**The ask:** the core runtime exposes service contracts; a user writes a plugin
against them that adds a custom node, connector, etc., and it becomes usable
**without restarting the service**.

Evidence below is read from the current tree (registry, engine dispatch, tool
runtime, code-package sets), not from the spec's intentions.

## Status against the codebase (added 2026-07-26)

A pointer, not a revision — the body below is a research record and is left as
written. What has moved since:

- **§6.1 (declarative types over a generic executor) partially shipped**, as
  DP-G G4/G5: `HttpOperationSpec` plus the generic runtime that interprets it,
  and the `KnowledgeSource` resource kind installed at runtime into
  `declarative_extensions`. That is problem **C**, for one family. Its
  versioning discipline landed as DP-H H1 (`docs/architecture.md` §17.8).
- **Palette wiring — the part of §6.1 that would let a declarative *node* reach
  the canvas — shipped** as DP-H H6: a workspace's declarative nodes are
  `Node`-family rows that appear in the palette and execute through the generic
  runtime, with `{item.*}` as their one additional templating namespace.
- **§5 / §8 item 4 (O2, drain-and-recycle) is built**, as DP-H batch 5
  (H11–H13), and close to as specified here: a `plugin_set` revision table
  written over an admin API is the desired state, reconciliation is
  `make plugins-recycle` on Compose or a pod-template annotation +
  `helm upgrade` on K8s, and convergence is inventory-hash equality read off the
  boot inventory this note pointed at. Two commitments were made explicit in the
  building: writing a revision can never cause code execution (so the API is
  safe to expose without touching SEC-G1's boot-only load), and a divergent
  component reports rather than refuses (a refusing old image would deadlock the
  rollout that fixes it). The one deliberate deferral is the watcher/controller
  — the operator's CD pipeline or a cron closes the loop. That is problem **A**,
  and it needed none of **B**, as this note argued. The claim is asserted per
  release by the journey's step 10: a durable run mid-flight across the recycle
  completes and resumed rather than restarted, and the newly declared plugin is
  in the inventory. Operator-facing docs: `https://docs.tamtree.io/self-hosting/` §*Updating
  plugins without downtime*.
- **§8 items 1–3 (fine-grained scopes, app identity + install lifecycle, event
  subscriptions) remain open and unowned.**
- **§6.2's host-callback table turned out to be real**: `HostServices` (DP-G G3)
  is nearly the set this note predicted an out-of-process `NodeRuntime` would
  need. The one member that is *not* remotable is `db()`, which §17.8 now states
  as the permanent isolation cost it is.

The planning for all of the above lives in the planning repo, under
`changes/2026-07-26-extensibility-scaffolding/` (DP-G) and
`changes/2026-07-26-extensibility-usability/` (DP-H).

---

## 1. The ask decomposes into three different problems

They get conflated, and they have very different costs:

| # | What "no restart" means | Difficulty |
|---|---|---|
| **A** | *No downtime, no operator babysitting.* A plugin lands and becomes usable automatically; in-flight runs don't fail. | **Low** — an ops mechanism, not an architecture change (§5) |
| **B** | *New extension code becomes executable in an already-running process.* | **High, and partly impossible in-process** (§2, §4) |
| **C** | *A user adds a node/connector to a live workspace without touching the deployment at all* (SaaS-shaped self-service). | **High, but already half-solved** (§3) |

Most operators asking for "no restart" want **A**. Most product roadmaps asking
for it want **C**. Only **B** is genuinely blocked by Python, and **B is not
required to deliver either A or C.** That is the central finding of this note.

---

## 2. The registry is not the obstacle

Worth stating up front, because it inverts the intuition:

- `PluginRegistry.register(group, name, impl, *, plugin=...)` is already a
  **public, runtime-callable method** ([registry.py:204](https://github.com/tamtree/tamtree/blob/main/packages/sdk/tamtree_sdk/registry.py#L204)).
- Every lookup returns a **fresh copy** built at call time —
  `dict(self._families[GROUP_NODES])` ([registry.py:235-236](https://github.com/tamtree/tamtree/blob/main/packages/sdk/tamtree_sdk/registry.py#L235-L236)).
- Node dispatch is a **per-step lookup**, not a boot-time binding:
  `impl = self._ctx.registry.nodes().get(node.type)`
  ([pipeline.py:577](https://github.com/tamtree/tamtree/blob/main/packages/engine/tamtree_engine/activities/pipeline.py#L577)).
- There is already a **per-workspace runtime gate** consulted at the step
  boundary — `PluginGate.disabled_plugins()`
  ([stores.py:338-346](https://github.com/tamtree/tamtree/blob/main/packages/engine/tamtree_engine/stores.py#L338-L346)) — whose docstring
  explicitly contemplates the plugin set changing *while a run is in flight*.

So mutating the live registry and having the very next step see it is
mechanically trivial today. Nothing caches a node implementation across steps.

The obstacles are elsewhere:

1. **Python cannot unload.** `discover()` calls `entry_point.load()` and
   *instantiates* the class immediately ([registry.py:158-166](https://github.com/tamtree/tamtree/blob/main/packages/sdk/tamtree_sdk/registry.py#L158-L166)).
   Once a module is in `sys.modules`, the process cannot forget it. **Install is
   re-scannable; uninstall and upgrade are not.** A hot-load that silently
   no-ops on upgrade is worse than no hot-load, because it will be trusted.
2. **SEC-G1.** In-process plugins can't be sandboxed, so boot is the only
   enforcement point that exists. A "reload plugins" endpoint is, definitionally,
   an API for making the server execute new code on request — the exact thing the
   trust model exists to prevent. See [cloud-extensibility.md](../cloud-extensibility.md):
   *tenant-authored code never executes in-process in a shared service.*
3. **Manifests are not just runtime.** A node manifest also drives the editor
   param panel, the `/v1/node-types` list that `tamtree validate` checks pins
   against, and the template `requires.plugins` contract check. A dynamic node
   type must appear in all of those or it is half-registered.

**Conclusion:** don't try to get new code into the running process. Make the
node type a *data record* that points at an out-of-process executor. That is
already how two other things in this codebase work.

---

## 3. What is already restart-free today

The platform has two working precedents, and they are the template for the whole
design. Neither required weakening SEC-G1.

### 3.1 MCP servers — restart-free connectors, shipped

A user registers an MCP server by URL into the `mcp_servers` table over
`/api/tools` at runtime ([tools_api.py:420](https://github.com/tamtree/tamtree/blob/main/packages/server/tamtree_server/tools_api.py#L420)); its
tools appear in the picker; `McpHttpToolRuntime` calls it per invocation, with
auth **resolved fresh on every call** from the stored credential rather than
captured on the spec ([tool_runtime_wiring.py:35-60](https://github.com/tamtree/tamtree/blob/main/packages/server/tamtree_server/tool_runtime_wiring.py#L35-L60)).

No restart. No in-process tenant code. The tenant's connector runs as the
tenant's own process. **For the "connector" half of the ask, this is already the
answer** — it is what `docs/cloud-extensibility.md` calls rung 4′.

### 3.2 Code-node package sets — restart-free third-party dependencies

The CN6 design is the closest existing analogue to what's being asked, and its
rules are worth copying verbatim:

- Packages are declared per Code node; validated and **hashed into a set** at
  **save time**, not run time. From
  [code_packages.py:9-12](https://github.com/tamtree/tamtree/blob/main/packages/server/tamtree_server/code_packages.py#L9-L12):
  > Resolution deliberately happens **here, at save time**, not at run time. Run
  > time would mean a registry fetch inside the sandbox's own step — the exact
  > implicit network grant D-CN3 exists to avoid. By the time a run starts, a set
  > is either warm or it is an honest error.
- Install and execute are **separate privilege domains**
  ([code_package_store.py:2-6](https://github.com/tamtree/tamtree/blob/main/packages/server/tamtree_server/code_package_store.py#L2-L6)):
  install runs in the worker with network and a timeout; execution runs in the
  SEC-D1 sandbox with **no network at all** and the cache mounted read-only.
- Cache keyed by `set_hash`, so a version change is a *different directory* and
  old pinned versions keep working.

New code becomes executable on a running worker, with no restart, because it
never enters the worker's own interpreter.

### 3.3 What is *not* covered

Custom **node types** — a new entry in the palette with its own manifest, ports,
and `execute()`. That is the actual gap, and §6/§7 address it.

---

## 4. Option matrix

| Option | Restart-free? | Trust model | Verdict |
|---|---|---|---|
| **O1.** `importlib.reload` + re-`discover()` in place | Install only; upgrade/uninstall broken | Breaks SEC-G1 outright | **Reject** |
| **O2.** Rolling worker/API recycle on plugin change | Yes, for the *operator* sense (A) | Unchanged — still boot-time load | **Adopt now** (§5) |
| **O3.** Generic MCP-backed node type + DB-defined manifests | Yes | Unchanged — no new code path | **Adopt next** (§6.1) |
| **O4.** `NodeRuntime` protocol + out-of-process node host | Yes | New, but sandboxed like `ToolRuntime` | **The real answer** (§6.2) |
| **O5.** Per-tenant worker pools that pip-install tenant plugins | Yes, per tenant | Unchanged (isolation by deployment) | Complementary, expensive (R8) |
| **O6.** Subinterpreters (PEP 684) / `multiprocessing` reload pools | Partially | Still in-process-ish; C-ext hazards | **Reject for now** (§8.4) |

---

## 5. The cheap win: drain-and-recycle (first of the execution track)

If the requirement is really **A** — "an operator shouldn't have to babysit a
restart" — then the architecture already permits a clean answer, and it costs
almost nothing:

**Temporal makes a worker restart invisible.** Activities are at-least-once with
retries; workflows resume from history; the crew harness resumes from its last
durable checkpoint rather than restarting the segment (§6.4.1). A worker that
drains and comes back does not fail in-flight runs. The API sits behind a load
balancer, so a rolling replace is equally invisible.

So: **plugin change → rolling recycle → new node types live in ~10s, zero
dropped runs, zero manual steps.** Concretely:

1. A `plugin_set` table (or a hash of the desired plugin manifest list) becomes
   the declared desired state, written through an admin API.
2. A supervisor/operator reconciles: build or update the venv/image, then roll
   the API and worker deployments. On K8s this is a Deployment annotation bump;
   on Compose it's `up -d --force-recreate` per service.
3. Workers already emit their boot inventory to `audit_log`
   ([audit_sink.py:97-103](https://github.com/tamtree/tamtree/blob/main/packages/server/tamtree_server/audit_sink.py#L97-L103)) — reconciliation
   is complete when every component's inventory hash matches the desired set.

This preserves SEC-G1 exactly (load is still boot-only, allowlist still applies,
inventory is still honest), needs no new trust story, and delivers what most
people mean. **It should be built regardless of whether §7 is.** It is also the
honest framing to put in the docs: *the process restarts; your service doesn't.*

What it does **not** deliver: per-workspace self-service on a shared multi-tenant
deployment (C). For that, continue.

---

## 6. Restart-free custom node types

### 6.1 Phase 1 — declarative node types over existing runtimes

A large fraction of "I need a custom node" is really "I need a connector with a
nice param panel." That can be data, not code:

- A `node_types` table (workspace-scoped) holding a **`NodeManifest` as JSON** —
  the same schema §17.2 already defines — plus an `executor` discriminator.
- Executors reuse what exists: `mcp` (call tool T on server S), `http` (the §17.2
  declarative `http` operation spec, whose format is *already frozen in the
  schema* and whose generic executor was deferred to v1.1 — this is the moment it
  earns its keep), or `code` (a stored Code-node body run in the SEC-D1 sandbox).
- `registry.nodes()` gains a **dynamic overlay**: the boot-time entry-point map,
  shadowed by workspace-scoped dynamic types resolved per step. Because dispatch
  is already a per-step dict lookup (§2), this is a small change at
  [pipeline.py:577](https://github.com/tamtree/tamtree/blob/main/packages/engine/tamtree_engine/activities/pipeline.py#L577) and at the
  manifest sources ([pipeline.py:252](https://github.com/tamtree/tamtree/blob/main/packages/engine/tamtree_engine/activities/pipeline.py#L252),
  [crew.py:122](https://github.com/tamtree/tamtree/blob/main/packages/engine/tamtree_engine/activities/crew.py#L122)).

**No new trust surface at all** — every executor is one that already exists and
is already sandboxed or already out-of-process. Zero tenant code in-process.
This is the highest value-per-risk item in the whole note.

### 6.2 Phase 2 — `NodeRuntime`: the service-contract design

This is the thing the ask actually describes: *the core exposes service
contracts; the plugin consumes them.* Model it as the exact sibling of
`ToolRuntime` (§17.6).

**Today, a node gets rich in-process capabilities.** `_NodeExecutionContext`
([pipeline.py:601-620](https://github.com/tamtree/tamtree/blob/main/packages/engine/tamtree_engine/activities/pipeline.py#L601-L620)) hands it
the workspace-scoped object store, the model resolver, the event publisher, the
credential provider, the Asset Library handle, and egress settings. **Those seams
*are* the service contract** — they just need to become a wire protocol instead
of Python objects:

```python
class NodeRuntime(Protocol):
    async def execute(
        self, node: NodeSpec, inputs: dict[str, list[Item]], *,
        workspace_id: str, idempotency_key: str | None, limits: ToolLimits,
    ) -> NodeResult: ...
```

**Host-callback contract** (the part that makes it a platform rather than a pipe)
— the node host calls *back* into the runtime over a per-invocation,
capability-scoped channel:

| Callback | Backed by | Scoping rule |
|---|---|---|
| `get_credential(type)` | `CredentialProvider` | only credentials the node's manifest declares |
| `resolve_model(name)` / `complete(...)` | `ModelResolver` | spend metered to the run; never hands over raw keys |
| `put_binary` / `get_binary` | `WorkspaceObjectStore` | already forgery-checked cross-tenant |
| `assets.*` | `AssetStore` | run/workspace-bound |
| `publish(event)` | `_publish` | §17.4 event stream |
| `knowledge.search`, `memory.*` | existing managed tools | unchanged |

Everything is mediated. The plugin never gets a raw key, a raw DB handle, or an
unscoped store — which is precisely what makes the capability manifest
*enforceable* rather than merely declared, closing the honest gap SEC-G1 admits
to for in-process plugins.

**Carry over the CN6 rules unchanged** (§3.2) — they are already proven here:

- **Resolve at publish time, never run time.** A flow version pins a
  `node_bundle_hash`. At publish, the bundle is fetched, verified, and warmed.
  At run time it is warm or it is an honest error. No registry fetch inside a step.
- **Install ≠ execute.** Fetch/install with network and a timeout, in the worker.
  Execute with SEC-D1 limits and no network unless the manifest declares egress.
- **Hash-keyed cache.** A version change is a different key; pinned old versions
  keep working. This is what finally makes *upgrade* work — the thing in-process
  reload can never do (§2.1).

**Transport:** a long-lived sidecar host process per bundle, JSON-RPC over stdio
or a unix socket, warmed at publish and pooled. Not MCP — MCP is tool-shaped
(one call, one result) and a node needs multi-port item streams, manifest-driven
params, trigger semantics, and event emission. Reusing MCP here would mean
extending MCP, which is worse than a small internal protocol.

**Isolation graduates exactly like `ToolRuntime` does:** subprocess on Compose
(self-host), per-pod + NetworkPolicy + optional gVisor on K8s. Same contract,
so flows don't change — and SEC-D3's rule (hosted multi-tenant requires the pod
profile) applies verbatim, no new judgment call.

### 6.3 What this buys, per audience

- **Self-host:** in-process plugins keep working (nothing regresses), plus O2
  removes the manual restart.
- **Cloud/multi-tenant:** `NodeRuntime` is the first path that makes a *code*
  package workspace-installable without violating the invariant — which is
  exactly what `cloud-extensibility.md` reserves as **R3 managed tools**. This
  note is arguably that item, generalized from tools to nodes.

---

## 7. The SaaS app model (contract-based, Shopify-shaped)

**The governing split, stated positively:**

> **In-process plugins are a core/self-host mechanism. The SaaS extension model
> is contract-based and out-of-process: the tenant hosts the component, the core
> exposes the contract.**

That is SEC-G1's cloud corollary as a *product surface* rather than a
restriction, and it is already the documented direction — tenant-hosted MCP
servers are "rung 4′, the official Cloud custom-tool path"
([cloud-extensibility.md](../cloud-extensibility.md)), with R3 managed tools next.
This section generalizes it from tools to the whole extension catalog.

Two development modes, deliberately different:

| | Core development | SaaS tenant extension |
|---|---|---|
| Who | Tamtree/self-host operator | Any workspace |
| Artifact | pip package, entry points | tenant-hosted service + manifest |
| Load | boot-time, restart on deploy (**fine**) | registration record, live, no restart |
| Trust | SEC-G1 allowlist + audited inventory | scoped grants + SEC-F4 supply-chain controls |

### 7.1 Shopify's pillars against what exists

| Pillar | Tamtree today | Gap |
|---|---|---|
| App manifest declaring scopes | `tamtree-plugin.toml` capabilities; template `requires` slots | No *app* identity distinct from a plugin; capabilities are declarations, not grants |
| Per-shop install/uninstall lifecycle | Per-workspace `mcp_servers` registration ([tools_api.py:420](https://github.com/tamtree/tamtree/blob/main/packages/server/tamtree_server/tools_api.py#L420)); slot binding at template import | No lifecycle events (install/upgrade/uninstall), no app-issued credential |
| **Platform → app calls** | **MCP tool invocation — works today** | Synchronous request/response only; no event subscriptions |
| **App → platform calls** | `/v1` + scoped API keys | **Scopes far too coarse** — only `run:flow`, `read:runs`, `write:flows`, `admin` ([v1.py:139](https://github.com/tamtree/tamtree/blob/main/packages/server/tamtree_server/v1.py#L139)); `admin` is what sync/import needs, so an app would demand it |
| Supply-chain review | **SEC-F4 ships today** — HTTPS-only, tool list snapshotted, changed name/description/schema flagged for re-approval (rug-pull detection), MCP tools default `side_effecting=true` | Marketplace/registry reserved post-v1 |

Platform→app is the strongest existing piece. App→platform is the weakest, and
is the smallest, best-bounded fix.

### 7.2 Which extension points can actually be remote

**The entry-point group list ([groups.py](https://github.com/tamtree/tamtree/blob/main/packages/sdk/tamtree_sdk/groups.py)) is already the
extension-point catalog.** Making it Shopify-shaped means asking, per Protocol,
whether it survives becoming a remote contract. Not all do:

| Extension point | Remotable? | Why |
|---|---|---|
| `tamtree.nodes` | ✅ | Per-step, coarse-grained, generous latency budget |
| `tamtree.tools` | ✅ already is | MCP |
| `tamtree.eval_judges` | ✅ | Offline, batch, latency-insensitive |
| `tamtree.knowledge_sources` | ✅ | Ingest-time, already IO-bound |
| `tamtree.skill_sources` | ✅ | Infrequent, git-sync-shaped |
| `tamtree.guardrails` | ⚠️ | Async tier fine; the **inline tier has an asserted latency budget** (§13) that a remote hop likely blows |
| `tamtree.memory_stores`, `tamtree.vector_stores` | ❌ | Hot path, per-query, bulk vectors over the wire |
| `tamtree.credential_providers` | ❌ | *Is* the secret-decryption path — remoting hands a tenant server the crown jewels |
| `tamtree.plugins` (`AuthProvider`, `WorkspaceResolver`, `EntitlementGate`) | ❌ | Per-request auth path; remoting is a latency and availability disaster. `AuditSink` alone is remotable (fire-and-forget) |

Roughly **five of ten** groups form the SaaS app surface. That is a defensible
product boundary — and it proves the in-process path can be *complemented*, never
deprecated.

### 7.3 Where the Shopify analogy breaks

Shopify apps are **asynchronous and eventually consistent**: a webhook fires, the
app acts later, and a slow app degrades only itself. A Tamtree custom node runs
**synchronously inside a durable workflow step**, so a slow or down tenant server
stalls a run that has already spent LLM budget.

This needs design Shopify never had to do:

- **Failure semantics as a stated contract.** Is a remote-node failure retryable,
  and for how long? Temporal's retry policy + heartbeats make this more tractable
  here than on most platforms — but it must be declared, not defaulted.
- **Timeouts and circuit breakers**, with breaker state visible to the tenant, so
  "my flows are failing" leads them to their own logs.
- **Publish-time health checks.** Reuse the CN6 rule (§3.2): verify at publish, so
  a run starts against a known-reachable component or fails honestly beforehand.

---

## 8. Recommendation

**Near-term, unblocks everything else (control-plane, no new trust surface):**

1. **Fine-grained `/v1` scopes.** Smallest, highest-leverage change; blocks the
   whole app model. Third-party apps must never be handed `admin`.
2. **App identity + install lifecycle.** An `apps` table, per-workspace install,
   app-issued scoped credentials, install/uninstall events. Generalizes
   `mcp_servers` rather than replacing it.
3. **Event subscriptions** (platform → app, async) — the missing direction. The
   internal event pipeline and SSE already exist; this is an outbound delivery
   surface over them.

**In parallel, the restart-free execution work:**

4. **Build O2 (drain-and-recycle) now.** Small, no trust change, delivers what
   most "no restart" requests actually mean. Reframe the docs accordingly.
5. **Then O3 (declarative node types).** Highest value-per-risk; makes
   "add a custom connector node, live, no restart" true for the common case using
   only mechanisms that already exist. Cashes in the frozen §17.2 `http` spec.
6. **Then O4 (`NodeRuntime`) as the strategic answer**, phased: protocol + local
   subprocess host → publish-time bundle resolution + hash cache → pod profile.
   The tenant-hosted variant is the SaaS profile of the same contract.
7. **Never O1.** Keep in-process load boot-only. Say plainly in the docs that
   in-process hot-reload is refused *by design*, and point at O3/O4 as the
   supported path — the same way SEC-G1 is stated honestly today.

Items 1–3 are independently useful even if 4–6 slip. Item 6 is the big one.

The through-line: **Tamtree already solved this shape twice** (MCP for
connectors, CN6 package sets for dependencies). The custom-node case should be
solved the same way, not by weakening the plugin trust model.

---

## 9. Open questions / hard parts

1. **Manifest surface parity.** A dynamic node type must reach `/v1/node-types`,
   the editor param panel, `tamtree validate` pins, and the template
   `requires.plugins` check. Are dynamic types workspace-scoped (then what does
   `tamtree validate --context` mean for a flow that moves between workspaces?)
   or instance-scoped? **This is the biggest unresolved design question.**
2. **Determinism and pins.** `tamtree compile` writes pinned node types and the
   determinism gate diffs `dist/`. If a node type can appear and disappear at
   runtime, what exactly does a pin promise? Probable answer: pin
   `type@bundle_hash`, resolved at publish, which strengthens rather than weakens
   the current guarantee.
3. **Per-invocation latency.** A subprocess/sidecar per node step is far more
   expensive than an in-process call. Needs a warm pool keyed by bundle hash, and
   a decision about which built-in nodes stay in-process (almost certainly all of
   them — this path is for third-party code only).
4. **Subinterpreters (O6).** PEP 684 per-interpreter GILs are tempting for
   cheap-ish isolation, but C extensions remain hazardous, unload is still not
   real, and it would put tenant code back in the same *process* — which SEC-G1
   and the Cloud invariant forbid regardless of GIL topology. Revisit only for
   the self-host performance case, never for Cloud isolation.
5. **Removal semantics.** Even out-of-process, a workspace disabling a node
   mid-run needs the existing `PluginGate` step-boundary behavior
   ([stores.py:338-346](https://github.com/tamtree/tamtree/blob/main/packages/engine/tamtree_engine/stores.py#L338-L346)) extended to dynamic
   types. That pattern already exists and should be reused, not reinvented.
6. **Audit honesty.** The `plugin.inventory` row is currently *per boot* and is
   "the record of what code the instance was actually running"
   ([audit_sink.py:97-103](https://github.com/tamtree/tamtree/blob/main/packages/server/tamtree_server/audit_sink.py#L97-L103)). Dynamic node
   types and installed apps make that record incomplete unless activation is
   itself audited per event. Non-negotiable if the audit log is to keep meaning
   what it says.
7. **Scope granularity design (§8 item 1).** What is the right axis — resource
   kind × verb (`flows:read`, `runs:write`), or capability-shaped
   (`knowledge:search`)? Getting this wrong is expensive: scopes are a public
   contract that third-party apps pin against, so the first cut is close to
   permanent. Note `V1_SCOPES` is currently asserted against at every route
   ([v1.py:207](https://github.com/tamtree/tamtree/blob/main/packages/server/tamtree_server/v1.py#L207)), which makes the mechanical
   migration cheap — it is the *taxonomy* that needs care, not the plumbing.
8. **Who is liable when a tenant-hosted component is down?** A Shopify app that
   is down degrades itself. A remote node that is down fails a durable run that
   already spent LLM budget. Needs a stated SLA posture, breaker semantics
   (§7.3), and a decision on whether repeated failures auto-disable the
   registration — reusing the `PluginGate` step-boundary pattern (item 5).
9. **Does the tenant-hosted node reuse MCP transport or the `NodeRuntime`
   protocol?** MCP is tool-shaped (one call, one result); nodes need multi-port
   item streams, manifest-driven params, trigger semantics, and event emission
   (§6.2). Reusing MCP means extending MCP. Unresolved, and it forks the
   implementation — decide before item 6 starts.
