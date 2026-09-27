"""The `ToolLimits` → `ExecLimits` seam (D17) cannot drop a limit.

`tamtree_exec` imports nothing of ours, so it has its own limits type and the
Code node copies a runtime's `ToolLimits` into it field by field
(`code.py`, at the `run_code` call). A field added to one and not the other
would be silently unenforced — a limit the author set and the sandbox never
saw. These fail first.
"""

import dataclasses

from tamtree_exec.code_execution import ExecLimits
from tamtree_plugin_sdk import ToolLimits


def test_the_two_types_carry_the_same_fields() -> None:
    assert {f.name for f in dataclasses.fields(ExecLimits)} == set(ToolLimits.model_fields)


def test_the_defaults_agree() -> None:
    tool, execution = ToolLimits(), ExecLimits()
    for field in dataclasses.fields(ExecLimits):
        expected = getattr(tool, field.name)
        if isinstance(expected, list):  # pydantic list vs the frozen tuple
            expected = tuple(expected)
        assert getattr(execution, field.name) == expected, field.name


def test_allow_network_means_the_same_thing() -> None:
    for level in ("off", "allowlist", "full"):
        assert ToolLimits(network=level).allow_network == ExecLimits(network=level).allow_network
