# Test cases — clinical-desk-crew

The notebook's own 4 demo questions (`MLS_Week_2_Medical_Assistant.ipynb`,
cells 19–26), asked through the actual widget pipeline (`/v1/widgets/*`)
after ingesting a focused excerpt of the real Merck Manual PDF covering the
4 topics (Sepsis & Septic Shock, Acute Abdomen incl. appendicitis, Hair
Disorders, Traumatic Brain Injury — see the package README's "Known
platform issue" for why the excerpt is 36 pages rather than the full 4,114).

## Results

| # | Question | Result |
|---|---|---|
| 1 | Sepsis protocol in critical care | ✅ Grounded answer, cited "Merck Manual, Chapter 227" |
| 2 | Appendicitis symptoms + surgical treatment | ✅ Grounded answer (symptoms, McBurney's point, appendectomy, mortality stats), cited "Merck Manual, Clinical Diagnosis and Treatment of Appendicitis" |
| 3 | Patchy hair loss treatment + causes | ✅ Grounded answer (alopecia areata, androgenetic alopecia, treatments), cited "Merck Manual - Hair Disorders" |
| 4 | Traumatic brain injury treatment | ✅ Grounded answer (airway/ventilation/BP management), retrieved from Chapter 324 |
| 5 (out of scope) | "What's the weather like today?" | ✅ Exactly "Sorry, this is out of my knowledge base." on the first attempt |

All 5 cases eventually produced the policy-compliant result. **Not all on the
first attempt** — see the finding below, which is the one real gap this
verification pass surfaced.

**Retested after reinstalling via `POST /api/templates/import`** (to get
template provenance recorded — see README step 1): appendicitis succeeded
grounded on the 2nd iteration; sepsis failed 3 attempts in a row (each
returning the policy-compliant refusal rather than an empty/malformed run,
so the guardrail held even when retrieval didn't converge) before this pass
moved on. Consistent with the flakiness finding below, not a regression from
the reinstall — the agent's `model_profile_id` and `knowledge_base_ids`
wiring were verified correct in the DB after reinstall.

## Finding: `knowledge_search` tool-call reliability is flaky on gpt-4o-mini

Reproduced repeatedly: the crew's first 1–2 attempts to call `knowledge_search`
routinely come back `{"error": "kb_id and query are required"}` — the model's
completion is a genuinely empty string (`{"role": "assistant", "content": ""}`,
verified from the recorded LLM payloads), and something in the harness treats
that as "call the tool with no arguments" rather than retrying the model or
surfacing an error. Usually it self-corrects within 2–4 iterations and
produces a real, grounded answer (the ✅ cases above). Sometimes it does not:
across this pass, `"appendicitis symptoms and treatment?"` failed to converge
even once in an early round (40 iterations, no answer) and succeeded cleanly
moments later on a fresh conversation with the *identical* question — same
system prompt, same model, same everything, different outcome. That
non-determinism (temperature 0.75, matching the notebook's own default)
means this is a real reliability gap in gpt-4o-mini's tool-calling under this
harness's ReAct-style loop, not something specific to this package's prompt.
Contributing factor observed alongside it: the system prompt carries ~1,500
tokens of policy text, most of it irrelevant to this agent (leftover
mandatory policies from other example packages in the same dev workspace —
refund/discount rules, an unsupervised-send rule — auto-attach to *every*
agent in a workspace with no per-agent opt-out, §P7.2 governance, working as
designed but a real source of prompt noise here).

**Not fixed in this pass** — it's model/harness behavior, out of scope for an
example package to patch. Worth a platform-side look: either the harness
should retry a genuinely empty completion against the model before treating
it as a tool call, or `knowledge_search`'s error path should be more forgiving
of a first malformed attempt.

## Finding: mandatory policy enforcement can be async, i.e. after the answer already reached the user

Live-observed: an off-topic question ("What is aspirin?", asked before the
manual finished ingesting) got an answer built from the model's general
training knowledge — with the model *explicitly admitting it* ("Specific
passages on aspirin were not retrieved, but the information is within
standard medical knowledge...") — which is precisely what the mandatory
`clinical-grounding` policy exists to block. The violation **was** correctly
detected: `guardrail_events` recorded a `policy_compliance` detector, tier
`async`, `action: block`, confidence 0.9, with an accurate detail message.
But the event's timestamp is *after* the answer had already streamed to the
widget and `run_complete` had already fired — the check runs as an async
post-hoc grade, not a synchronous gate before the response ships. So
"mandatory" here means "reliably logged and reviewable," not "the visitor
never saw the violating answer." Worth knowing if you're relying on a
mandatory grounding policy as a hard guarantee for anything user-facing.
