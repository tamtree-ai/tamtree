# ADR 0003 — REST + SSE + webhooks; no new protocol

**Status** Accepted · **Decided** 2026-09-15 · **Accepted** 2026-09-26 (merged to `main` as `fcbb7c88`)

*Planned in the `2026-09-15-engine-api` planning subproject. Code citations are pinned to
`dd0c3634`, the `main` this decision was taken against.*

---

## Context

Opening a surface for third-party apps invites the question of whether REST is still the right
wire format, or whether gRPC, GraphQL or WebSockets would serve better. The question is
reasonable and recurring, and nothing in the repo answers it — so it gets re-asked, and risks
being re-answered differently by whoever asks next.

Tamtree already speaks several protocols. They are **allocated by caller**, not chosen once:

| Caller | Protocol | Status |
|---|---|---|
| An app's backend or frontend | REST + JSON over `/v1` | shipped |
| Anything watching a run | SSE (`GET /v1/runs/{id}/stream`) | shipped, P10.12/CW1 |
| External systems starting work | inbound webhooks `POST /webhook/{path}` | shipped |
| An app receiving results | **outbound webhooks** | **the gap this subproject closes** |
| An agent consuming workflows | MCP at `/v1/mcp` | shipped, P5.5 |
| Code-node sandboxes, in-cluster | gRPC | designed, `2026-08-21-external-runtime` subproject |

## Decision

**The engine API adds no new wire format.** REST for commands and reads, SSE for live
progress, outbound webhooks for async notification — the same triad every comparable public
API ships, and the shape Tamtree already had minus its callback half.

### Why not gRPC

gRPC is correct for in-cluster, service-to-service, latency-sensitive traffic, which is exactly
why the `2026-08-21-external-runtime` subproject chooses it for per-workspace Code-node pods (mTLS,
inside the cluster, "gRPC-fast transport vs stdin/stdout JSON"). That decision stands. It is
the wrong tool *here* for four reasons:

1. **Browsers cannot speak it.** gRPC needs HTTP/2 framing a browser will not give you;
   grpc-web plus an Envoy-class proxy is the workaround. That is an infrastructure hop bolted
   onto the one surface whose purpose is that a web app talks to it.
2. **The traffic profile does not reward it.** A Tamtree call triggers a run and then waits
   seconds to minutes on an LLM. Binary framing saves microseconds against that. It is not an
   optimisation, it is a rounding error.
3. **SSE replay is already load-bearing.** The Redis Stream entry id **is** the SSE `id:`
   field, so `Last-Event-ID` reconnect-and-replay-from-exact-position comes free from the
   protocol (§6.10). gRPC server-streaming would mean reimplementing resumption by hand —
   replacing something shipped and correct with something new and not.
4. **Integration cost is part of the product.** `curl` working unaided, Postman working, and
   the idiom being one every developer and every model already knows is worth more, for an
   agency motion where the customer's own developers integrate, than any wire-format win.

*(If RPC ergonomics on a public surface are ever genuinely wanted, Connect RPC is the modern
answer — gRPC-compatible but plain HTTP/1.1 JSON, so browsers and curl work unproxied. Still
not indicated here.)*

### Why not GraphQL

GraphQL wins where clients compose unpredictable reads across a large object graph — GitHub
v4, Shopify, thousands of entity types. The public Tamtree model is about eight resources with
known access patterns: flow → run → steps / events / output / assets, plus approvals and usage.
There is little over-fetching to solve.

Two costs are not preference but mechanism:

1. **Authorization stops being provable by enumeration.** Every `/v1` route declares exactly
   one scope and a collection test **fails the build** on any route that does not
   (`v1.py:266 @ dd0c3634`, default-deny per SEC-A5). That is authz you verify by listing routes. GraphQL
   has one endpoint, so scoping moves into field-level resolvers — a strictly harder thing to
   prove correct, with no equivalent gate, on a surface whose entire job is exposing one
   tenant's data to third-party code.
2. **Rate limiting breaks.** `KeyRateLimiter` counts requests at the `_v1_auth` chokepoint
   (P9.7), and per-key rpm / daily quota / max-concurrency all rest on "a request is a request".
   Under GraphQL one POST has unbounded cost; GitHub had to build a query-cost points system to
   cope. Adopting GraphQL means rebuilding P9.7 — and the budget kill-switch that rides the same
   chokepoint — before the first query is served.

The filter design in the API contract (`docs/extend/api.md`) follows from this: `metadata.<k>=<value>` matches
exact scalars only, no operators, no nesting. **Anything richer is a query language, and a
query language on a public surface is a rate-limiting problem.**

### Why not WebSockets

Already settled by §6.10, and there is no `WebSocket` anywhere in `packages/server` or
`packages/engine`. It stays settled:

- The traffic is **one-directional** — the server pushes run events; the client's writes are
  ordinary POSTs (approve, message, cancel). A bidirectional channel buys nothing.
- **`Last-Event-ID` is in the SSE protocol**, and Tamtree maps the Redis Stream entry id
  directly onto it. WebSockets would hand-roll resumption.
- SSE is **plain HTTP**: it survives any proxy, load balancer or CDN without sticky sessions or
  special upgrade handling.

### MCP is not an alternative

`/v1/mcp` publishes a workspace's flows as MCP tools. That is a **second consumer**, not a
competing format: where the client is an agent rather than a frontend, it is already the
answer, and it needs no portal built at all. Nothing here changes it.

## Consequences

- No new transport, client generator, or proxy enters the stack. The existing OpenAPI snapshot,
  generated Python/TS clients, `_v1_auth` chokepoint, rate limiter and budget gate all keep
  working unchanged — which is why batches A–D are lifts rather than construction.
- Public filtering stays deliberately narrow (exact scalar matches, cursor paging, no
  operators). This is a decision with a reason, not an unfinished feature; a future request for
  richer querying reopens **this** ADR, not the filter code.
- The one thing built is outbound webhooks — completing a pair, since inbound already exists —
  with HMAC-SHA256 signing that deliberately mirrors inbound verification (SEC-E3, 300 s
  tolerance), so a customer implements one recipe rather than two.

## Notes

"REST" here means HTTP + JSON with resource-shaped URLs described by OpenAPI — what the
industry means by the word in practice. It is not strict hypermedia-driven REST, and neither is
any comparable API.
