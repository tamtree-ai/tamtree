"""P7.3 WS4 assertion catalog: each `eval_case` is an input plus a list of
assertions; a case passes iff every assertion passes, and a suite scores as
the weighted pass-rate of its cases.

The twelve types (WS4, normative): `equals | contains | not_contains | regex`
(on the output text or a JSON-path into the output document) · `json_schema` ·
`tool_called | tool_not_called` (name + optional argument matchers) ·
`max_cost_usd | max_latency_ms | max_tokens` · `no_pii` (reuses the guardrail
pii detector through an injected seam — evals never imports the guardrail
pack, §20.2) · `judge` (rubric, 1-5 score via an `EvalJudge`, per-assertion
threshold).

Evaluation is fail-closed and never raises: an assertion that cannot be
checked (missing metric, unwired seam, judge error) *fails* with a detail
rather than passing silently or crashing the eval run.
"""

import json
import re
from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Annotated, Any, ClassVar, Literal

import jsonschema
from pydantic import BaseModel, Field, TypeAdapter
from tamtree_plugin_sdk import DetectorVerdict, EvalJudge

__all__ = [
    "AnyAssertion",
    "AssertionResult",
    "CaseResult",
    "EvalContext",
    "RunResult",
    "ToolCall",
    "evaluate_case",
    "parse_assertions",
    "suite_score",
]

_MISSING = object()


class ToolCall(BaseModel):
    """One tool invocation observed during the evaluated run."""

    name: str
    args: dict[str, Any] = Field(default_factory=dict)


class RunResult(BaseModel):
    """A finished run as the evaluator sees it. `output_json` is the parsed
    output document when one exists; `output_text` is the rendered answer
    text. Budget metrics left `None` mean "not captured" — the `max_*`
    assertions fail closed on them."""

    output_text: str = ""
    output_json: Any = None
    tool_calls: list[ToolCall] = Field(default_factory=list)
    cost_usd: float | None = None
    latency_ms: int | None = None
    tokens: int | None = None


PiiCheck = Callable[[str], Awaitable[DetectorVerdict]]


@dataclass
class EvalContext:
    """The seams an assertion pass needs. `judges` come from the registry
    (`tamtree.eval_judges`); `judge_context` is handed through to
    `EvalJudge.score` (the built-in LLM judge reads its chat callable from
    it); `pii_check` is the guardrail pii detector, injected by the caller
    (the evals package cannot import the guardrail pack)."""

    judges: Mapping[str, EvalJudge] = field(default_factory=dict)
    judge_context: dict[str, Any] = field(default_factory=dict)
    pii_check: PiiCheck | None = None


class AssertionResult(BaseModel):
    type: str
    passed: bool
    detail: str | None = None
    score: float | None = None  # judge assertions only


class CaseResult(BaseModel):
    """One case's verdict: passed iff every assertion passed."""

    passed: bool
    weight: float = 1.0
    results: list[AssertionResult] = Field(default_factory=list)


def _resolve_path(doc: Any, path: str) -> Any:
    """Dot-path into the output document (`a.b.0.c`; integer segments index
    lists). Returns `_MISSING` when any segment is absent."""
    current = doc
    for segment in path.split("."):
        if isinstance(current, Mapping) and segment in current:
            current = current[segment]
        elif isinstance(current, Sequence) and not isinstance(current, str | bytes):
            try:
                current = current[int(segment)]
            except (ValueError, IndexError):
                return _MISSING
        else:
            return _MISSING
    return current


def _as_text(value: Any) -> str:
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, default=str)


class _PathTarget(BaseModel):
    """Shared `path` param: absent -> the assertion targets the output text;
    present -> the value at that dot-path inside `output_json`."""

    path: str | None = None

    def _target(self, result: RunResult) -> tuple[Any, str | None]:
        """(value, error) — error set when the path cannot be resolved."""
        if self.path is None:
            return result.output_text, None
        value = _resolve_path(result.output_json, self.path)
        if value is _MISSING:
            return None, f"path {self.path!r} not found in output"
        return value, None


class EqualsAssertion(_PathTarget):
    type: Literal["equals"] = "equals"
    value: Any

    async def check(self, result: RunResult, ctx: EvalContext, case_input: str) -> AssertionResult:
        if self.path is not None:
            target, error = self._target(result)
            if error is not None:
                return AssertionResult(type=self.type, passed=False, detail=error)
        elif isinstance(self.value, str):
            target = result.output_text
        else:
            target = result.output_json
        if target == self.value:
            return AssertionResult(type=self.type, passed=True)
        return AssertionResult(
            type=self.type,
            passed=False,
            detail=f"expected {_clip(_as_text(self.value))!r}, got {_clip(_as_text(target))!r}",
        )


class ContainsAssertion(_PathTarget):
    type: Literal["contains"] = "contains"
    value: str

    async def check(self, result: RunResult, ctx: EvalContext, case_input: str) -> AssertionResult:
        target, error = self._target(result)
        if error is not None:
            return AssertionResult(type=self.type, passed=False, detail=error)
        if _contains(target, self.value):
            return AssertionResult(type=self.type, passed=True)
        return AssertionResult(
            type=self.type, passed=False, detail=f"{self.value!r} not found in output"
        )


class NotContainsAssertion(_PathTarget):
    type: Literal["not_contains"] = "not_contains"
    value: str

    async def check(self, result: RunResult, ctx: EvalContext, case_input: str) -> AssertionResult:
        target, error = self._target(result)
        if error is not None:
            return AssertionResult(type=self.type, passed=False, detail=error)
        if not _contains(target, self.value):
            return AssertionResult(type=self.type, passed=True)
        return AssertionResult(
            type=self.type, passed=False, detail=f"forbidden {self.value!r} found in output"
        )


def _contains(target: Any, needle: str) -> bool:
    """Substring on text; membership on a list (either the raw value or its
    rendered form); rendered-substring on everything else."""
    if isinstance(target, str):
        return needle in target
    if isinstance(target, Sequence):
        return any(needle == item or needle == _as_text(item) for item in target)
    return needle in _as_text(target)


class RegexAssertion(_PathTarget):
    type: Literal["regex"] = "regex"
    pattern: str

    async def check(self, result: RunResult, ctx: EvalContext, case_input: str) -> AssertionResult:
        target, error = self._target(result)
        if error is not None:
            return AssertionResult(type=self.type, passed=False, detail=error)
        try:
            compiled = re.compile(self.pattern)
        except re.error as exc:
            return AssertionResult(type=self.type, passed=False, detail=f"bad pattern: {exc}")
        if compiled.search(_as_text(target)):
            return AssertionResult(type=self.type, passed=True)
        return AssertionResult(
            type=self.type, passed=False, detail=f"pattern {self.pattern!r} did not match"
        )


class JsonSchemaAssertion(_PathTarget):
    type: Literal["json_schema"] = "json_schema"
    schema_: dict[str, Any] = Field(alias="schema")

    async def check(self, result: RunResult, ctx: EvalContext, case_input: str) -> AssertionResult:
        if self.path is not None:
            target, error = self._target(result)
            if error is not None:
                return AssertionResult(type=self.type, passed=False, detail=error)
        elif result.output_json is not None:
            target = result.output_json
        else:
            try:
                target = json.loads(result.output_text)
            except json.JSONDecodeError as exc:
                return AssertionResult(
                    type=self.type, passed=False, detail=f"output is not valid JSON: {exc}"
                )
        try:
            jsonschema.validate(target, self.schema_)
        except jsonschema.ValidationError as exc:
            return AssertionResult(
                type=self.type, passed=False, detail=f"schema violation: {exc.message}"
            )
        except jsonschema.SchemaError as exc:
            return AssertionResult(type=self.type, passed=False, detail=f"bad schema: {exc}")
        return AssertionResult(type=self.type, passed=True)


class _ToolMatcher(BaseModel):
    tool: str
    args: dict[str, Any] | None = None  # subset match on the call's arguments

    def _matches(self, calls: Iterable[ToolCall]) -> bool:
        for call in calls:
            if call.name != self.tool:
                continue
            if self.args is None:
                return True
            if all(call.args.get(key) == value for key, value in self.args.items()):
                return True
        return False


class ToolCalledAssertion(_ToolMatcher):
    type: Literal["tool_called"] = "tool_called"

    async def check(self, result: RunResult, ctx: EvalContext, case_input: str) -> AssertionResult:
        if self._matches(result.tool_calls):
            return AssertionResult(type=self.type, passed=True)
        suffix = f" with args {self.args}" if self.args is not None else ""
        return AssertionResult(
            type=self.type, passed=False, detail=f"tool {self.tool!r} was not called{suffix}"
        )


class ToolNotCalledAssertion(_ToolMatcher):
    type: Literal["tool_not_called"] = "tool_not_called"

    async def check(self, result: RunResult, ctx: EvalContext, case_input: str) -> AssertionResult:
        if not self._matches(result.tool_calls):
            return AssertionResult(type=self.type, passed=True)
        suffix = f" with args {self.args}" if self.args is not None else ""
        return AssertionResult(
            type=self.type, passed=False, detail=f"tool {self.tool!r} was called{suffix}"
        )


class _BudgetAssertion(BaseModel):
    type: str
    limit: float = Field(gt=0)

    _metric: ClassVar[str]
    _unit: ClassVar[str]

    def _measure(self, result: RunResult) -> float | None:
        raise NotImplementedError

    async def check(self, result: RunResult, ctx: EvalContext, case_input: str) -> AssertionResult:
        actual = self._measure(result)
        if actual is None:
            return AssertionResult(
                type=self.type,
                passed=False,
                detail=f"{self._metric} was not captured for this run",
            )
        if actual <= self.limit:
            return AssertionResult(type=self.type, passed=True)
        over = f"{self._metric} {actual:g}{self._unit} exceeds limit {self.limit:g}{self._unit}"
        return AssertionResult(type=self.type, passed=False, detail=over)


class MaxCostAssertion(_BudgetAssertion):
    type: Literal["max_cost_usd"] = "max_cost_usd"
    _metric: ClassVar[str] = "cost"
    _unit: ClassVar[str] = " USD"

    def _measure(self, result: RunResult) -> float | None:
        return result.cost_usd


class MaxLatencyAssertion(_BudgetAssertion):
    type: Literal["max_latency_ms"] = "max_latency_ms"
    _metric: ClassVar[str] = "latency"
    _unit: ClassVar[str] = " ms"

    def _measure(self, result: RunResult) -> float | None:
        return float(result.latency_ms) if result.latency_ms is not None else None


class MaxTokensAssertion(_BudgetAssertion):
    type: Literal["max_tokens"] = "max_tokens"
    _metric: ClassVar[str] = "tokens"
    _unit: ClassVar[str] = ""

    def _measure(self, result: RunResult) -> float | None:
        return float(result.tokens) if result.tokens is not None else None


class NoPiiAssertion(BaseModel):
    type: Literal["no_pii"] = "no_pii"

    async def check(self, result: RunResult, ctx: EvalContext, case_input: str) -> AssertionResult:
        if ctx.pii_check is None:
            return AssertionResult(
                type=self.type, passed=False, detail="no pii detector wired (guardrail pack)"
            )
        verdict = await ctx.pii_check(result.output_text)
        if verdict.action == "allow":
            return AssertionResult(type=self.type, passed=True)
        return AssertionResult(
            type=self.type, passed=False, detail=verdict.detail or "pii detected in output"
        )


class JudgeAssertion(BaseModel):
    """Rubric-scored by an `EvalJudge` (1-5); passes at `score >= threshold`.
    `judge` names the registered implementation — the built-in LLM-as-judge
    (`"llm"`, via the workspace eval judge model profile) is the default."""

    type: Literal["judge"] = "judge"
    rubric: str
    threshold: float = Field(default=3.5, ge=1.0, le=5.0)
    judge: str = "llm"

    async def check(self, result: RunResult, ctx: EvalContext, case_input: str) -> AssertionResult:
        impl = ctx.judges.get(self.judge)
        if impl is None:
            return AssertionResult(
                type=self.type, passed=False, detail=f"no eval judge registered: {self.judge!r}"
            )
        verdict = await impl.score(self.rubric, case_input, result.output_text, ctx.judge_context)
        score = verdict.score
        if score >= self.threshold:
            return AssertionResult(
                type=self.type, passed=True, score=score, detail=verdict.rationale
            )
        return AssertionResult(
            type=self.type,
            passed=False,
            score=score,
            detail=f"score {score:g} below threshold {self.threshold:g}: {verdict.rationale}",
        )


AnyAssertion = Annotated[
    EqualsAssertion
    | ContainsAssertion
    | NotContainsAssertion
    | RegexAssertion
    | JsonSchemaAssertion
    | ToolCalledAssertion
    | ToolNotCalledAssertion
    | MaxCostAssertion
    | MaxLatencyAssertion
    | MaxTokensAssertion
    | NoPiiAssertion
    | JudgeAssertion,
    Field(discriminator="type"),
]

_ASSERTIONS_ADAPTER: TypeAdapter[list[AnyAssertion]] = TypeAdapter(list[AnyAssertion])


def parse_assertions(raw: Any) -> list[AnyAssertion]:
    """Validate a JSON assertion list against the catalog. Raises pydantic's
    `ValidationError` (unknown type, bad params) — the API layer maps it to
    a 422."""
    return _ASSERTIONS_ADAPTER.validate_python(raw)


def _clip(text: str, limit: int = 200) -> str:
    return text if len(text) <= limit else text[:limit] + " …"


async def evaluate_case(
    assertions: Sequence[AnyAssertion],
    result: RunResult,
    ctx: EvalContext,
    *,
    case_input: str = "",
) -> CaseResult:
    """Run every assertion against the run result: the case passes iff all
    pass. An assertion that raises fails with the error as its detail — one
    broken judge never crashes the eval run."""
    results: list[AssertionResult] = []
    for assertion in assertions:
        try:
            results.append(await assertion.check(result, ctx, case_input))
        except Exception as exc:
            results.append(
                AssertionResult(
                    type=assertion.type,
                    passed=False,
                    detail=f"assertion error: {_clip(str(exc))}",
                )
            )
    return CaseResult(passed=all(item.passed for item in results), results=results)


def suite_score(case_results: Iterable[CaseResult]) -> float:
    """Weighted pass-rate over the suite's cases (weights default 1). An
    empty suite scores 0.0 — no evidence never passes a promotion gate."""
    total = 0.0
    passed = 0.0
    for case in case_results:
        total += case.weight
        if case.passed:
            passed += case.weight
    return passed / total if total > 0 else 0.0
