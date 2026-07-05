"""Minimal semver matching for plugin contract requirements (§17.8, §20.3).

Supported requirement forms: exact ("1.0.0", partial "1.0" = prefix match) and
caret ranges ("^1", "^1.0", "^1.0.2"): same major (or same major+minor when
major is 0) and version >= the requirement floor.
"""


def parse_version(version: str) -> tuple[int, int, int]:
    parts = version.strip().split(".")
    if not 1 <= len(parts) <= 3 or not all(p.isdigit() for p in parts):
        raise ValueError(f"invalid semver {version!r}")
    numbers = [int(p) for p in parts] + [0, 0]
    return numbers[0], numbers[1], numbers[2]


def satisfies(version: str, requirement: str) -> bool:
    requirement = requirement.strip()
    actual = parse_version(version)
    if requirement.startswith("^"):
        floor = parse_version(requirement[1:])
        if floor[0] == 0:
            return actual[0] == 0 and actual[1] == floor[1] and actual >= floor
        return actual[0] == floor[0] and actual >= floor
    given = requirement.split(".")
    return all(actual[i] == int(part) for i, part in enumerate(given))
