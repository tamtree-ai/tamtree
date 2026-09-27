"""D16 (F) — what a persisted step-log record holds, and what it costs.

The behaviour under test is the storage-time cap and the `None`-means-never-
captured rule, the same two questions `test_run_state_snapshot.py` asks of
`$vars`. The emit sites — a node calling `report_logs`, the drain onto the step
row on both the success and the failure path — are exercised by the pipeline
suite.
"""

from tamtree_engine.models import (
    LOGS_TRUNCATED_MARKER,
    MAX_LOG_BYTES,
    MAX_LOG_LINES,
    capped_logs,
)


def test_never_captured_is_not_printed_nothing() -> None:
    # The distinction the whole nullable column exists for. `None` is a Set
    # node, a pre-D16 row, or a step still in its opening `running` state; `[]`
    # is a Code step whose code ran and printed nothing. A reader shown "no
    # output" for the first would be told something false about the second.
    assert capped_logs(None) is None
    assert capped_logs([]) == []


def test_output_that_fits_is_stored_whole() -> None:
    lines = ["starting", "fetched 3 rows", "done"]
    assert capped_logs(lines) == lines


def test_the_tail_is_kept_not_the_head() -> None:
    # The opposite of `capped_variables`, and deliberately: the last line a
    # failing step printed is the one next to the failure. A snapshot has no
    # ordering to privilege; logs are nothing but ordering.
    lines = [f"line {i}" for i in range(MAX_LOG_LINES + 50)]
    capped = capped_logs(lines)
    assert capped is not None
    assert capped[0] == LOGS_TRUNCATED_MARKER
    assert capped[-1] == f"line {MAX_LOG_LINES + 49}"
    assert len(capped) == MAX_LOG_LINES + 1  # the marker is not one of the kept lines


def test_the_byte_cap_binds_before_the_line_cap_when_lines_are_large() -> None:
    # Ten lines, well under the line cap, and far over the byte cap: a step that
    # prints a payload per iteration is the ordinary way this happens.
    lines = ["x" * (MAX_LOG_BYTES // 4) for _ in range(10)]
    capped = capped_logs(lines)
    assert capped is not None
    assert capped[0] == LOGS_TRUNCATED_MARKER
    assert len("\n".join(capped[1:]).encode()) <= MAX_LOG_BYTES
    assert len(capped) < len(lines)


def test_one_line_over_the_whole_budget_keeps_its_tail() -> None:
    # A printed JSON blob. Returning the marker alone would make a step that
    # printed something look like one that did not, and unlike a JSON object a
    # line cut mid-way is still readable prose.
    capped = capped_logs(["head" + "x" * MAX_LOG_BYTES + "tail"])
    assert capped is not None
    assert capped[0] == LOGS_TRUNCATED_MARKER
    assert capped[1].endswith("tail")
    assert len(capped[1].encode()) <= MAX_LOG_BYTES


def test_output_at_the_caps_is_not_marked_truncated() -> None:
    # The marker is a claim that something was dropped. Emitting it for output
    # that exactly fit would teach readers to ignore it.
    lines = [f"line {i}" for i in range(MAX_LOG_LINES)]
    assert capped_logs(lines) == lines


def test_a_multibyte_line_is_measured_in_bytes_not_characters() -> None:
    # The column is bytes and so is the cap; counting characters would let a
    # log of emoji cost four times its budget.
    lines = ["🌲" * (MAX_LOG_BYTES // 8) for _ in range(4)]
    capped = capped_logs(lines)
    assert capped is not None
    assert len("\n".join(capped[1:]).encode()) <= MAX_LOG_BYTES
