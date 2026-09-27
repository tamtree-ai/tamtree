# `packages/evals` (`tamtree_evals`)

The built-in eval **judges, assertion catalog, and scoring pack** (P7.3). Same
pattern as `packages/guardrails`: the kernel ships zero judges, this pack is
the built-in set, loaded like any community plugin.

## What's here

- `assertions.py` — the 12-type WS4 assertion catalog as a pydantic
  discriminated union, `AnyAssertion`: `EqualsAssertion`,
  `ContainsAssertion`/`NotContainsAssertion`, `RegexAssertion`,
  `JsonSchemaAssertion`, `ToolCalledAssertion`/`ToolNotCalledAssertion` (name +
  arg-subset matchers), `MaxCostAssertion`/`MaxLatencyAssertion`/
  `MaxTokensAssertion` (budget assertions, fail-closed if the metric wasn't
  captured), `NoPiiAssertion` (reuses the guardrail PII detector via an
  injected `EvalContext.pii_check` seam — never imports `tamtree_guardrails`),
  `JudgeAssertion` (rubric-scored 1–5 via a named `EvalJudge`, default
  threshold 3.5). Plus `EvalContext`, `RunResult`, `CaseResult`,
  `evaluate_case()`, `suite_score()` (weighted pass-rate; an empty suite
  scores 0.0), `parse_assertions()`.
- `judge.py` — `LlmJudge`, the default `"llm"`-named `EvalJudge`
  implementation; reads its chat callable from `context["chat"]`, asks for a
  single-line JSON `{"score", "rationale"}`.

## Contracts

`pyproject.toml`: `[project.entry-points."tamtree.eval_judges"] builtin =
"tamtree_evals:JUDGES"`; `tamtree-plugin.toml` declares `kinds =
["eval_judge"]`. `JUDGES: list[EvalJudge] = [LlmJudge()]` in `__init__.py`.

## Depends on / depended on by

Depends on `tamtree-kernel`, `jsonschema`, `pydantic>=2.9`. Depended on
**directly** by `packages/server` (`evalgateway.py`, `evals_api.py`) — unlike
`guardrails`, this package is imported as a library, not only discovered
through entry points; the server calls `parse_assertions`/`evaluate_case`/
`suite_score` directly.

## Start here

`assertions.py`. Evaluation never raises to the caller — an unresolvable
path, a missing judge, or a judge error all become a *failed* assertion with a
`detail` string, never an exception. This package is deliberately isolated
from `tamtree_guardrails` (§20.2): the `no_pii` assertion cannot import the
guardrail pack, so the PII check is dependency-injected by the caller (the
server wires it at evaluation time).
