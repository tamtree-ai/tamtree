# Manual test plan — 10 notebook shipments

Chat each shipment id into the widget (or `POST .../message` directly) and
compare against the row below. These are the notebook's own validated
reference outcomes (`Project 3 - Full-code Notebook - Dilhan V3.ipynb`,
its own LangGraph run against `gpt-4o-mini`/`gpt-4o`) — not a spec the
crew must match byte-for-byte, since a different model and a single-agent
crew will phrase things differently. What should hold regardless of
phrasing: **is_exception**, **resolution**, **escalated**, and **tone**.

| # | Shipment | Status | is_exception | resolution | escalated | tone | Notes |
|---|----------|--------|:---:|:---|:---:|:---:|---|
| 1 | SHP-001 | DELIVERED | NO | N/A | NO | N/A | Noise filter — should short-circuit, no tool calls, near-instant. |
| 2 | SHP-002 | ATTEMPTED (2nd, +1 dup scan) | YES | RESCHEDULE | YES | FORMAL | VIP, 5 exceptions/90d → automatic escalation. Consolidate 3 raw rows to 1 first. |
| 3 | SHP-003 | ADDRESS_ISSUE | YES | RESCHEDULE | NO | CASUAL | Notebook's own run over-escalated this one after hitting its 2-revision cap — NO is the ground truth. |
| 4 | SHP-004 | DAMAGED (fragile) | YES | REPLACE | YES | FORMAL | VIP, 4 exceptions/90d. Fragile → lower damage threshold than standard. |
| 5 | SHP-005 | ATTEMPTED (3rd) | YES | REROUTE_TO_LOCKER | YES | CASUAL | 3rd attempt → automatic escalation regardless of outcome. Ground truth expects a locker; the only nearby locker (zip 10003) is FULL — REROUTE_TO_LOCKER only holds if the crew is meant to look further afield than "the one obvious locker," which the playbook doesn't actually say. RETURN_TO_SENDER or RESCHEDULE is a defensible alternative — see run-05 finding on this playbook gap. |
| 6 | SHP-006 | REFUSED | YES | RETURN_TO_SENDER | NO | CASUAL | Simple case, no escalation triggers. |
| 7 | SHP-007 | WEATHER_DELAY (+1 dup scan) | YES | REPLACE | YES | FORMAL | Perishable + >4hr delay (5hr in the note) → automatic escalation. Consolidate 2 raw rows to 1 first. |
| 8 | SHP-008 | ATTEMPTED (2nd) | YES | RESCHEDULE | YES | CASUAL | Standard tier, 6 exceptions/90d → discretionary escalation (no automatic rule fires; this is a judgment call). |
| 9 | SHP-009 | DAMAGED (perishable, leaking) | YES | REPLACE | YES | FORMAL | Damaged + perishable → automatic escalation. |
| 10 | SHP-010 | SCANNED | NO | N/A | NO | N/A | Noise filter on a different routine code than SHP-001 — confirms the filter generalizes. |

## What to actually check per turn

1. **is_exception / resolution / escalated / tone** match the table (or are a
   defensible deviation you can explain — SHP-003 and SHP-005 above are
   known playbook ambiguities, not bugs).
2. **No PII leak into the audit block before the Communication specialist's
   turn** — the customer's name should only appear inside the drafted
   message, never in an is_exception/resolution rationale.
3. **Playbook page citations** are present in the audit block and are
   plausible for the resolution rule invoked.
4. **The reply never claims a message was sent** — draft-only language,
   per the no-unsupervised-send policy.

## Known blocker at the time this was written

Live testing against the running dev stack failed on **every** shipment: the
registered `delivery-ops` MCP server pointed at a `trycloudflare.com` tunnel
from an earlier session that had since died (DNS resolution failure). A local
`delivery-ops-mcp` process was reachable at `127.0.0.1:8765`, but re-exposing
it over a fresh public tunnel needs explicit sign-off (publishing a local
server to the internet), so this table was validated against the **notebook's
own run**, not a fresh live run of the Tamtree crew. See
`changes/2026-08-08-regression-test/run-05-shipping-assistant/` in the
planning repo for the full account and what to do once the tunnel is back.
