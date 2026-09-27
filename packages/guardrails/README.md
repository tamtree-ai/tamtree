# `packages/guardrails` (`tamtree_guardrails`)

The first-party guardrail **detector pack** — input/output content checks, not
a generic policy engine. Per its docstring: "the WS4 detector table as
`GuardrailDetector` implementations, registered through `tamtree.guardrails`
— the kernel ships zero detectors; this pack is the built-in set, loaded like
any community plugin." It guards both directions (`passes: {"in", "out"}`)
against PII leakage, prompt injection, malformed structured output, oversized
input, unsafe/flagged content, ungrounded RAG answers, and workspace policy
violations.

## What's here

- `detectors.py` — the inline/regex tier (`tier="inline"`, budgeted ≤50ms):
  `SizeFormatDetector` (max bytes/tokens, priority 10), `InjectionHeuristicsDetector`
  (regex jailbreak phrasings + base64 blob smuggling, priority 20),
  `SchemaDetector` (JSON-schema validation, priority 30, verdict `regenerate`),
  `PiiDetector` (email/phone/card-with-Luhn/IBAN/SSN/high-entropy-secret regex
  + Shannon-entropy check, priority 40, verdict `redact`).
- `judges.py` — the async LLM-as-judge tier (`tier="async"`):
  `ModerationDetector` (priority 50, `escalate_to_human`),
  `InjectionLlmDetector` (priority 55), `GroundednessDetector` (priority 60,
  checks output claims against `ctx.config["chunks"]`),
  `PolicyComplianceDetector` (priority 70, mandatory vs. advisory enforcement
  against `ctx.config["policies"]`). Every judge-tier check routes through
  `ctx.judge` and fails if none is wired.

## Contracts

`pyproject.toml`: `[project.entry-points."tamtree.guardrails"] builtin =
"tamtree_guardrails:DETECTORS"`; `tamtree-plugin.toml` declares `kinds =
["guardrail"]`. `DETECTORS: list[GuardrailDetector]` in `__init__.py` is the
registration target — every class satisfies `GuardrailDetector` from
`tamtree_kernel`.

## Depends on / depended on by

Depends on `tamtree-kernel` + `jsonschema`. Not directly imported by other
packages — it's loaded purely via entry-point discovery by the server's
`PluginRegistry`, exactly like a community plugin, registered no more
specially than a third party's. `packages/evals`' `no_pii` assertion reuses
"the guardrail pii detector through an injected seam" but **never imports**
this package directly — import-linter's §20.2 boundary between the two
extension packs.

## Start here

`detectors.py` for the fast tier, then `judges.py` for the LLM tier.
Registry names must avoid slashes (`size/format` → `size_format`).
