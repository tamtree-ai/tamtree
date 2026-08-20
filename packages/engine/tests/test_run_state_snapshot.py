"""§6.7 / D4 — what a persisted `$vars` snapshot holds, and what it costs.

The behaviour under test is the storage-time cap and the `None`-means-never-
captured rule. The emit sites are exercised end to end by the pipeline suite.
"""

from tamtree_engine.models import (
    MAX_VARIABLE_VALUE_BYTES,
    TRUNCATION_MARKER,
    capped_variables,
)


def test_never_captured_stays_never_captured() -> None:
    # `None` is not `{}`. A pre-P4a row and a flow that declares no variables
    # are different facts, and every layer above renders them differently.
    assert capped_variables(None) is None
    assert capped_variables({}) == {}


def test_a_snapshot_that_fits_is_stored_whole() -> None:
    state = {"retries": 3, "label": "draft", "seen": ["a", "b"]}
    assert capped_variables(state) == state


def test_an_oversized_value_is_replaced_not_shortened() -> None:
    # A JSON object cut at a byte boundary is not a smaller object, it is a
    # broken one — and a reader who cannot tell will trust it.
    state = {"small": 1, "huge": "x" * (MAX_VARIABLE_VALUE_BYTES + 1)}
    capped = capped_variables(state)
    assert capped == {"small": 1, "huge": TRUNCATION_MARKER}


def test_trimming_one_value_leaves_the_others_readable() -> None:
    # The per-value pass exists so that one variable holding a whole API
    # response does not cost the reader every other variable.
    state = {"a": 1, "b": "y" * (MAX_VARIABLE_VALUE_BYTES + 1), "c": True}
    assert capped_variables(state) == {"a": 1, "b": TRUNCATION_MARKER, "c": True}


def test_many_small_variables_keep_their_names() -> None:
    # The snapshot backstop: no single value is the culprit, so the per-value
    # pass cannot help. Names survive — which variables existed is the half a
    # reader can still act on, and it is the half that stays small.
    state = {f"v{i}": "z" * 900 for i in range(60)}
    capped = capped_variables(state)
    assert capped is not None
    assert set(capped) == set(state)
    assert set(capped.values()) == {TRUNCATION_MARKER}


def test_an_unserializable_value_is_marked_rather_than_failing_the_write() -> None:
    # One bad value must not cost the whole snapshot: the step already ran.
    capped = capped_variables({"ok": 1, "bad": {1, 2, 3}})
    assert capped == {"ok": 1, "bad": TRUNCATION_MARKER}
