# Cloud extensibility: what runs where

Tamtree's [deep-customization ladder](architecture.md) has no ceiling — but a
multi-tenant SaaS and a single-tenant self-host cannot offer the top rungs the
same way. This page states, per rung, **what runs on self-host vs Tamtree
Cloud**, and names the official Cloud custom-code surfaces. It makes explicit the
principle that [SEC-G1](architecture.md) states about plugins.

## The invariant

> **Tenant-authored code never executes in-process in a shared service.** On
> Tamtree Cloud, custom code reaches execution only through (a) the sandboxed
> Code node, (b) MCP servers the tenant hosts, (c) `ToolRuntime`-isolated managed
> tools (R3), or (d) the tenant's own dedicated worker pools (R8). In-process
> plugins (§17.8) remain a self-host/verified-image (R7) mechanism.

This keeps the microkernel (D10) intact: Cloud extensibility is a *deployment
posture* question (which `ToolRuntime` / worker shape runs the code), never a new
plugin architecture. The same artifact — compiled flow YAML, a plugin wheel, a
template zip — is what the gates, secret scan, and marketplace review analyze,
statically, on the laptop and on Cloud alike.

## What a Cloud tenant can do today, by who you are

The rungs below are a *capability* ladder, not a difficulty ladder, and reading
them in order has misled people about which path is theirs. Ordered by persona
instead:

**If you do not write code**, the declarative tier is your path, and it is a
complete one. Author a connector, a canvas node, or a polling trigger as YAML;
install it from a template package; bind your credential; test it against the
vendor before you save. No pip, no restart, no operator — it is data, so it works
on Cloud exactly as it works on a laptop. See
[Building a plugin](building-a-plugin.md#the-declarative-tier-walked-through).

**If you write code**, you have three surfaces, in increasing order of effort:
the sandboxed Code node (rung 3 below) for a few lines in a step; an **MCP
server you host** (rung 4′) for a real service in the language you like; and, if
you self-host or run a verified image, an in-process plugin (rung 4).

The distinction that matters, and that this page used to blur: **rung 4′ is the
developer path**. It is the official Cloud custom-*tool* path, and it requires
you to host a service. It is not the no-code answer, and someone who does not
want to operate a server should be pointed at the declarative tier instead.

## The matrix (per ladder rung)

The ladder: visual editor → `{{ }}` expressions → code nodes → Python SDK
(custom nodes & tools) → Git sync + CLI → full REST API.

| Rung | Self-host | Tamtree Cloud |
|---|---|---|
| **1. Visual editor** | ✅ hosted | ✅ hosted — identical |
| **2. `{{ }}` expressions** | ✅ evaluated in-engine (sandboxed) | ✅ identical — expressions are data, not tenant processes |
| **3. Code nodes** (sandboxed Python/JS) | ✅ subprocess sandbox (SEC-D1) + egress policy (D-CN8) | ✅ **same sandbox** — the first blessed tenant-code path on Cloud |
| **4. Python SDK** (custom nodes & tools / plugins, §17.8) | ✅ `pip install` into the image/venv at boot (SEC-G1) | ⛔ **never in-process.** Custom tools on Cloud = **your MCP server** (rung 4′, below); managed tools via `ToolRuntime` (R3) and verified in-image plugins (R7) follow |
| **4′. MCP servers** (tenant-hosted) | ✅ register a local/remote MCP server as tools | ✅ **the official Cloud custom-tool path for developers** — your code runs as *your* process and you host it; Tamtree only calls the protocol (`tamtree new tool --mcp`). The no-code Cloud path is rung 4″ below |
| **4″. Declarative extensions** (§17.8 declarative tier) | ✅ imported like any template package | ✅ **available today** — the extension is *data*: a spec a generic core runtime interprets, shipped as YAML in a template package |
| **5. Git sync + CLI** | ✅ config-as-code | ✅ identical — the artifact is data; the local→cloud move is a re-bind (§17.9 slots), never a rewrite |
| **6. Full REST API** | ✅ `/v1` + typed clients | ✅ identical — `/v1`, SSE, MCP-server surface, typed clients |

**Reading the table:** every rung is available on Cloud *except* running
tenant-authored Python **in-process** (rung 4). That capability is replaced on
Cloud by three isolation postures, in order of arrival:

1. **MCP servers (rung 4′) — today.** The tenant hosts the server; Tamtree binds
   it as a [`requires.mcp` slot](architecture.md) and calls it over the protocol.
   Scaffold one with `tamtree new tool --mcp <name>`.
2. **Managed tools (R3) — next.** A tenant tool package executes only through
   `ToolRuntime` in the per-tool-pod profile (own pod, default-deny
   NetworkPolicy, per-tool egress allowlist, own scoped secret, optional gVisor —
   §17.6/WS8). This is what makes a *code* package workspace-installable on Cloud.
3. **Verified plugins (R7) / per-tenant deployments (R8) — later.** Curated
   community plugins baked into the shared image after review (n8n model), and
   dedicated tenant worker pools that pip-install the tenant's plugins into their
   own image on tenant-scoped task queues.

#### What "verified" will mean (R7)

The program has had no stated bar, which is worse than a strict one: an author
cannot aim at a criterion nobody wrote down. The **initial** criterion, adopted
as such and expected to tighten:

| Gate | Why this one |
|---|---|
| **OSI-permissive license** | The plugin ships inside a shared image; a copyleft or bespoke licence makes that a legal question rather than a review question. |
| **Zero external runtime dependencies** | Borrowed from n8n's community-node rule, and the single highest-leverage gate: a plugin's transitive dependencies are the shared image's supply chain, and they are what review cannot meaningfully audit. Vendor SDKs are what MCP servers (rung 4′) and managed tools (R3) are *for*. |
| **Contract tests green** | `tamtree plugin test` against the SDK's conformance suite, under `mypy --strict`. Boot checks member *presence*; the suite is what catches a wrong signature. |
| **Manifest permissions minimal for the family** | A knowledge source asking for `database` is a review conversation, not an approval. |

Mechanical and auditable beats aspirational and vague: every line above can be
checked by a script, and a bar that can be checked is one an author can pass
without negotiating. Tightening later is easy; loosening is not, which is why
this starts strict.

### Rung 4″: the declarative tier

Rung 4″ is not a fourth isolation posture — it isolates nothing, because there is
nothing to isolate. A declarative extension (§17.8) is a **spec interpreted by a
generic core runtime**: the runtime is first-party code that already ships in the
image, and the tenant contributes only configuration. So it needs no sandbox, no
pod, no operator and no restart — it flows through the same template-import
pipeline as any other package, with the same secret scan, draft install and
promotion gate.

That makes it the **only** extension path a Cloud tenant can take without waiting
for R3 or R7 — and every family that gains a declarative tier gains a Cloud story
on the day it lands. Which families those are is the capability matrix in §17.8;
where a family is code-only, the matrix says so and gives the reason.

This is an **addition** to the ladder, not a softening of the invariant above.
Rung 4 is exactly as closed on Cloud as it was: tenant-authored *code* still never
executes in-process in a shared service. Rung 4″ does not carry tenant code.

## Why self-host can do more

A self-host operator *is* the tenant, so "in-process plugin" and "shared service"
never conflict — the SEC-G1 controls (boot-only load, `TAMTREE_PLUGINS_ALLOWED`
allowlist, audited boot inventory) are sufficient because there is no other tenant
to isolate from. Cloud carries the extra isolation burden, and answers it with the
postures above rather than by weakening the plugin trust model.

The declared **plugin set** and its drain-and-recycle rollout
([Updating plugins without downtime](self-hosting.md#updating-plugins-without-downtime))
belong entirely to that self-host lane, with exactly one Cloud role beside it: it
is how *Tamtree* rolls an R7-verified plugin into the shared image with no dropped
runs. It is never a tenant-facing surface on shared Cloud — those endpoints are
refused outright on the hosted profile — and the tenant lane remains the
declarative tier (rung 4″).
