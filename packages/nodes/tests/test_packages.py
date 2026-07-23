"""T3.1: Code-node package spec validation and set hashing (CN6).

The declaration side only — resolution and install are T3.2. What matters here
is that an invalid or ambiguous declaration is refused at save time, and that
the same declaration always produces the same `set_hash`.
"""

import pytest
from tamtree_nodes.packages import MAX_PACKAGES_PER_NODE, build_packages, set_hash


def test_a_bare_name_is_allowed_and_means_resolve_latest_once() -> None:
    specs = build_packages([{"name": "requests"}])
    assert specs[0].name == "requests"
    assert specs[0].version is None  # locked at first resolve, never per-run


def test_rows_may_also_be_plain_strings() -> None:
    # A flow written by hand or by the API shouldn't need the row wrapper.
    assert build_packages(["requests"]) == build_packages([{"name": "requests"}])


def test_specs_are_sorted_so_ordering_does_not_change_the_hash() -> None:
    one = build_packages([{"name": "b-pkg"}, {"name": "a-pkg"}])
    two = build_packages([{"name": "a-pkg"}, {"name": "b-pkg"}])
    assert one == two
    assert set_hash(one, language="python") == set_hash(two, language="python")


def test_the_hash_changes_when_a_version_changes() -> None:
    # The property the whole cache design rests on: a different closure is a
    # different key, so an older flow keeps the packages it was tested with.
    pinned = build_packages([{"name": "requests", "version": "2.31.0"}])
    other = build_packages([{"name": "requests", "version": "2.32.0"}])
    assert set_hash(pinned, language="python") != set_hash(other, language="python")


def test_the_hash_is_language_scoped() -> None:
    specs = build_packages([{"name": "left-pad"}], language="javascript")
    assert set_hash(specs, language="javascript") != set_hash(specs, language="python")


def test_empty_declarations_are_fine() -> None:
    assert build_packages(None) == []
    assert build_packages([]) == []


def test_a_version_range_is_refused_with_the_reason() -> None:
    # A range would let a rerun install different code than was tested, which
    # defeats locking entirely.
    with pytest.raises(ValueError, match="exact version"):
        build_packages([{"name": "requests", "version": "^2.31.0"}])
    with pytest.raises(ValueError, match="exact version"):
        build_packages([{"name": "requests", "version": ">=2.0"}])


def test_a_bogus_package_name_is_refused() -> None:
    with pytest.raises(ValueError, match="valid PyPI package name"):
        build_packages([{"name": "not a package"}])


def test_npm_scoped_names_are_accepted_and_uppercase_is_not() -> None:
    assert build_packages([{"name": "@scope/thing"}], language="javascript")
    with pytest.raises(ValueError, match="valid npm package name"):
        build_packages([{"name": "Left-Pad"}], language="javascript")


def test_listing_a_package_twice_is_refused_rather_than_resolved() -> None:
    # Picking either row silently is how a pin gets lost.
    with pytest.raises(ValueError, match="listed twice"):
        build_packages([{"name": "requests", "version": "2.31.0"}, {"name": "requests"}])


def test_the_per_node_cap_is_enforced() -> None:
    rows = [{"name": f"pkg-{i}"} for i in range(MAX_PACKAGES_PER_NODE + 1)]
    with pytest.raises(ValueError, match="at most 10 packages"):
        build_packages(rows)


def test_a_row_without_a_name_is_refused() -> None:
    with pytest.raises(ValueError, match="needs a name"):
        build_packages([{"version": "1.0.0"}])
