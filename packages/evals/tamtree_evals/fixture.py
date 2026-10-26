"""Step Workbench 2.2: `FlowFixture`, a workflow test case's data.

A conversation case is an `input` (`{message}`); a workflow case is a fixture:
which part of the flow runs (`scope`), what the trigger emits, which steps
don't run and what they output instead (`mocks`, one port each — that is how a
test picks an If's branch or a Switch's case), `$vars` overrides, step setting
overrides (`overrides`: the same flow under another configuration — a model, a
prompt, a threshold), which side-effecting steps may really run (`live`), and
which version of the flow the case was written against (`basis`).
Every other side-effecting step dry-runs, or the side-effect guard refuses it
(D8).

Stored as `eval_cases.fixture` (jsonb, `v: 1`). Validated here so the API, the
template package parser and the eval gateway agree on one shape.
"""

from collections.abc import Collection
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

__all__ = [
    "FixtureBasis",
    "FixtureMock",
    "FixtureRecord",
    "FixtureScope",
    "FixtureTrigger",
    "FlowFixture",
    "fixture_node_ids",
    "replayed_mocks",
    "stale_steps",
    "stale_variables",
]


class FixtureScope(BaseModel):
    model_config = ConfigDict(extra="forbid")

    #: `flow`: the whole flow from the trigger. `step`: one step plus the
    #: unmocked upstream it reads from. `from`: a step and everything after it.
    kind: Literal["flow", "step", "from"] = "flow"
    node: str | None = None

    @model_validator(mode="after")
    def _node_matches_kind(self) -> "FixtureScope":
        if self.kind == "flow" and self.node is not None:
            raise ValueError("a flow-scoped fixture names no node")
        if self.kind != "flow" and not self.node:
            raise ValueError(f"a {self.kind!r}-scoped fixture must name its node")
        return self


class FixtureTrigger(BaseModel):
    model_config = ConfigDict(extra="forbid")

    #: Which trigger, in a flow with several. Omitted: the flow's trigger.
    node: str | None = None
    #: §17.1 items, `{"json": {...}, "binary": {...}}`.
    items: list[dict[str, Any]] = Field(default_factory=list)


class FixtureRecord(BaseModel):
    """The settings that made a pin's output (send-plan S10): the step's
    effective settings as it ran. A record, never run: a pinned step replays
    its output, and an unpinned one runs with the draft's settings. The editor
    compares it with the draft to say a pin is out of date (drift is derived,
    never stored)."""

    model_config = ConfigDict(extra="forbid")

    params: dict[str, Any] = Field(default_factory=dict)
    #: The run the output was recorded from.
    at_run: str | None = None
    #: `definition_hash` of the definition that run executed.
    definition_hash: str | None = None


class FixtureMock(BaseModel):
    model_config = ConfigDict(extra="forbid")

    port: str = "main"
    items: list[dict[str, Any]] = Field(default_factory=list)
    # Both left out of a stored fixture while unset, so a stub reads as it
    # always has.
    #: Saved from a run: the settings that produced `items`. Absent on a
    #: hand-written stub or a pin moved from the draft.
    recorded: FixtureRecord | None = Field(default=None, exclude_if=lambda value: value is None)
    #: False: unpinned (send-plan D10). The output and its record stay in the
    #: case, for Compare and to pin again, but the step runs.
    replay: bool = Field(default=True, exclude_if=lambda value: value is True)
    #: Keep in Evals (send-plan D8): an Evals run replays a recorded pin only
    #: on a step that sends something, so the case tests the rest; true keeps
    #: this one replayed there too. A stub with no record always replays.
    in_evals: bool = Field(default=False, exclude_if=lambda value: value is False)


class FixtureBasis(BaseModel):
    """The flow a case was written against (flow-test-management E1): saved
    from a run, the run's; downloaded as a template, the draft's. Never what
    the case runs against — a case runs against the draft (or the published
    version, for a gate run) — only what tells "changed since" apart."""

    model_config = ConfigDict(extra="forbid")

    #: The published version, or null for a draft.
    flow_version: int | None = None
    #: `definition_hash` of that definition.
    definition_hash: str
    #: The kind of step (node type) each step the case names was, so a case
    #: tells "the same step, its settings changed" from "this id is now another
    #: kind of step" (test-case-configuration K2). Optional: a hand-written
    #: case or an older one has none, and is then checked by its settings alone.
    steps: dict[str, str] = Field(default_factory=dict)


class FlowFixture(BaseModel):
    model_config = ConfigDict(extra="forbid")

    v: Literal[1] = 1
    scope: FixtureScope = Field(default_factory=FixtureScope)
    trigger: FixtureTrigger | None = None
    mocks: dict[str, FixtureMock] = Field(default_factory=dict)
    variables: dict[str, Any] = Field(default_factory=dict)
    #: Step settings this case runs with instead of the flow's: `{step: {param:
    #: value}}`, each value replacing that param (flow-test-management R1).
    overrides: dict[str, dict[str, Any]] = Field(default_factory=dict)
    live: list[str] = Field(default_factory=list)
    basis: FixtureBasis | None = None

    @model_validator(mode="after")
    def _trigger_for_a_whole_flow(self) -> "FlowFixture":
        # flow-test-management R3: a test case tests the whole flow, from its
        # trigger. A part of the flow is what Test step and Continue from here
        # are for; they are not test cases.
        if self.scope.kind != "flow":
            raise ValueError("a test case tests the whole flow: its scope must be 'flow'")
        if self.trigger is None:
            raise ValueError("a flow-scoped fixture needs `trigger` (its items may be empty)")
        overlap = sorted(set(self.live) & set(replayed_mocks(self)))
        if overlap:
            raise ValueError(f"steps both mocked and allowed live: {overlap}")
        return self


def replayed_mocks(fixture: FlowFixture) -> dict[str, FixtureMock]:
    """The mocks a run replays: every one but those unpinned (`replay: false`,
    send-plan D10), which only keep their recording."""
    return {node_id: mock for node_id, mock in fixture.mocks.items() if mock.replay}


def applied_overrides(fixture: FlowFixture) -> dict[str, dict[str, Any]]:
    """The kept settings a run lays over the draft: every step's but those of a
    step unpinned from its recording (`replay: false`, send-plan D10), which
    runs with the draft's settings — its kept ones stay in the record."""
    unpinned = {
        node_id
        for node_id, mock in fixture.mocks.items()
        if not mock.replay and mock.recorded is not None
    }
    return {
        step: dict(params) for step, params in fixture.overrides.items() if step not in unpinned
    }


def fixture_node_ids(fixture: FlowFixture) -> set[str]:
    """Every step id the fixture names."""
    named = set(fixture.mocks) | set(fixture.live) | set(fixture.overrides)
    if fixture.scope.node:
        named.add(fixture.scope.node)
    if fixture.trigger is not None and fixture.trigger.node:
        named.add(fixture.trigger.node)
    return named


def stale_steps(fixture: FlowFixture, node_ids: Collection[str]) -> list[str]:
    """Step ids the fixture names that the flow no longer has. Not an error
    at save time — the case reads as **stale**, naming them, and its run fails
    with that reason."""
    known = set(node_ids)
    return sorted(node_id for node_id in fixture_node_ids(fixture) if node_id not in known)


def stale_variables(fixture: FlowFixture, declared: Collection[str]) -> list[str]:
    """Variable names the fixture sets that the flow no longer declares — read
    the same way as `stale_steps`, a warning on the case rather than a refusal."""
    known = set(declared)
    return sorted(name for name in fixture.variables if name not in known)
