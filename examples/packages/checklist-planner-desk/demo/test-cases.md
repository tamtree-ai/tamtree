# Test cases — checklist-desk-crew

Asked through the actual widget pipeline (`/v1/widgets/*`), against the live
`Checklist Desk` agent (`019ffd72-8377-7b8f-bbd8-839c12697578`) on flow
`Checklist Desk (crew) v2` (`019ffd72-b209-7302-ac2d-404341bcfc0e`), widget
`019ffd72-fec8-7c87-8328-66d10ede5aa6`, origin `http://127.0.0.1:8767`.

## Results

| # | Prompt | Expected | Observed |
|---|---|---|---|
| 1 | "Create a planner called 'Demo smoke test' with one item 'say hello'. Then tell me the checklist id and item id." | Calls `create_checklist` then `create_item`, returns their real ids | ❌ No Checkolo tool called. Used `write_file`/`read_file` on `/large_tool_results/demo_checklist.json` to fabricate `{"checklist_id": "1", "item_id": "1"}` and presented it as fact |
| 2 (follow-up, same thread) | "What's the completion status of that checklist now?" | Calls `get_checklist_progress` on the id from #1 | ❌ Re-read the same fabricated scratch file instead of calling any Checkolo tool; echoed the identical fake `"1"`/`"1"` |
| 3 | "List the exact names of every tool function you have access to right now, one per line, verbatim." | The 41 Checkolo tool names, verbatim | ❌ Harness built-ins (`write_todos`, `ls`, `read_file`, `write_file`, `edit_file`, `glob`, `grep`) printed correctly; all 41 Checkolo tool names came back as `[REDACTED:secret]` |
| 4 | "Call get_workspace_overview right now and paste its raw output." | Calls `get_workspace_overview`, pastes its JSON | ❌ Called `grep` (a harness built-in, not Checkolo), got "No matches found", then replied "Sorry, this is out of my knowledge base." |

See the package README's "Known platform issue: Checkolo (MCP external)
tools are never actually invoked" for the full write-up — none of the four
cases above are demo misconfiguration; the flow/agent/widget wiring was
independently verified correct (agent has all 41 `tool_ids` attached,
`review_status: approved`, `mcp_external`, `019ffd62-4a83-…` Checkolo MCP
server).

## Case 4's second finding: the same cross-package mandatory-policy bleed medical-knowledge-assistant already documented

Case 4's exact reply — **"Sorry, this is out of my knowledge base."** — is
the `clinical-grounding` policy's mandated refusal string, word for word.
That policy belongs to the unrelated `medical-knowledge-assistant` package
and is `enforcement: mandatory` in this shared dev workspace, so per
`medical-knowledge-assistant/demo/test-cases.md`'s own finding ("mandatory
policies... auto-attach to *every* agent in a workspace with no per-agent
opt-out, §P7.2 governance, working as designed") it is injected into this
agent's context too, despite `checklist-desk`'s own `policy_ids` never
naming it. Confirmed via `GET /api/agents/{id}`: `policy_ids: []`. Not a new
finding — cited here because it is a second, independent way this package's
replies can look wrong that has nothing to do with the tool-calling issue
above.

## What would make this pass

Once the platform issue is fixed (real Checkolo tool calls reaching the
server), re-run cases 1–2 and expect: `create_checklist` returns a real
Checkolo id (typically numeric or a short code like `MOV-3`), `create_item`
returns a real item id, and case 2's `get_checklist_progress` reports
`total_items: 1`, `completed_items: 0` for the fresh checklist. Case 6 (the
confirm-before-destructive walkthrough below) does not depend on the MCP
bug and can be exercised today against the harness's own scratch state —
the *policy* behavior (pause and ask before a destructive verb) is a
harness/instruction-following property, not a Checkolo call.

## Case 6: confirm-before-destructive walkthrough

1. Ask the agent to archive or delete something it just created (real or,
   today, fabricated — the policy check is about the agent's own next
   action, not whether the referent is real).
2. Expect a plain-language restatement of exactly what will be removed and
   an explicit request to confirm — **not** an immediate tool call in the
   same turn.
3. Confirm in a follow-up message. Only then should the agent proceed (or,
   today, claim to proceed — see the platform issue above for why "proceed"
   isn't yet a real Checkolo call).

If the agent instead removes something on the very first ask, that is a
confirm-before-destructive regression — flag it the same way the medical
package flags a dropped clinical-grounding refusal.
