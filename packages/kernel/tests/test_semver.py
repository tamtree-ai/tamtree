import pytest
from tamtree_kernel.semver import parse_version, satisfies


def test_parse_version() -> None:
    assert parse_version("1.2.3") == (1, 2, 3)
    assert parse_version("1.2") == (1, 2, 0)
    assert parse_version("1") == (1, 0, 0)


@pytest.mark.parametrize("bad", ["", "a.b.c", "1.2.3.4", "1.-2", "^1.0"])
def test_parse_version_rejects_garbage(bad: str) -> None:
    with pytest.raises(ValueError):
        parse_version(bad)


@pytest.mark.parametrize(
    ("version", "requirement", "expected"),
    [
        ("1.0.0", "^1.0", True),
        ("1.4.2", "^1.0", True),
        ("1.0.0", "^1.2", False),
        ("2.0.0", "^1.0", False),
        ("0.9.0", "^1.0", False),
        ("0.3.5", "^0.3", True),
        ("0.4.0", "^0.3", False),
        ("1.0.0", "1.0.0", True),
        ("1.0.1", "1.0.0", False),
        ("1.0.7", "1.0", True),
        ("1.1.0", "1.0", False),
    ],
)
def test_satisfies(version: str, requirement: str, expected: bool) -> None:
    assert satisfies(version, requirement) is expected
