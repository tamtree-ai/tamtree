"""Code-node package specs (CN6 / T3.1).

The declaration side of D-CN3: turning the `packages` param's rows into a
validated, canonically-ordered spec and the `set_hash` that identifies it.

This lives in the nodes package, not the server, for the same reason
`build_inputs` does: the node and the studio endpoint must agree exactly on what
a spec *is*, and the only way to guarantee that is one implementation. Resolution
and installation are the worker's job (T3.2) and are not here.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any, NamedTuple, Protocol

__all__ = [
    "MAX_PACKAGES_PER_NODE",
    "PackagePaths",
    "PackageProvider",
    "PackageSpec",
    "PackageUnavailable",
    "build_packages",
    "set_hash",
]

#: D-CN7 cap. Env-overridable server-side; this is the hard shape of the rule.
MAX_PACKAGES_PER_NODE = 10

# Registry naming rules, deliberately strict. PyPI normalises case and
# punctuation; npm is lowercase and allows one scope. We validate rather than
# normalise, so what a lockfile records is what the author typed and can read
# back — silent rewriting of a package name is how a typosquat hides (MC-5).
_PYPI_NAME = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?$")
_NPM_NAME = re.compile(r"^(@[a-z0-9][a-z0-9._-]*/)?[a-z0-9][a-z0-9._-]*$")

#: Exact versions only. A range would let a rerun install different bytes than
#: the run that was tested — the whole point of locking (D-CN3).
_PYPI_VERSION = re.compile(r"^[0-9][0-9A-Za-z.!+-]*$")
_NPM_VERSION = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+(?:[-+][0-9A-Za-z.-]+)?$")

_RANGE_HINTS = ("^", "~", ">", "<", "*", " - ", "||")


class PackageSpec(NamedTuple):
    name: str
    #: `None` means "resolve the latest once, then record it" (D-CN3). It never
    #: means "latest at every run".
    version: str | None


def _validate_name(name: str, language: str) -> None:
    pattern = _PYPI_NAME if language == "python" else _NPM_NAME
    if not pattern.match(name):
        registry = "PyPI" if language == "python" else "npm"
        raise ValueError(f"{name!r} isn't a valid {registry} package name")


def _validate_version(name: str, version: str, language: str) -> None:
    if any(hint in version for hint in _RANGE_HINTS):
        raise ValueError(
            f"{name}: give an exact version like 1.2.3, not a range — "
            "ranges would let a rerun install different code than you tested"
        )
    pattern = _PYPI_VERSION if language == "python" else _NPM_VERSION
    if not pattern.match(version):
        raise ValueError(f"{name}: {version!r} isn't a valid version")


def build_packages(rows: Any, *, language: str = "python") -> list[PackageSpec]:
    """Validate the `packages` param's rows into a canonical spec list.

    Sorted by name, so two authors who typed the same packages in a different
    order get the same `set_hash` and share one resolution.
    """
    if rows in (None, ""):
        return []
    if not isinstance(rows, list):
        raise ValueError("Packages must be a list of rows")
    if len(rows) > MAX_PACKAGES_PER_NODE:
        raise ValueError(
            f"a code step can use at most {MAX_PACKAGES_PER_NODE} packages "
            f"(this one lists {len(rows)})"
        )

    specs: dict[str, PackageSpec] = {}
    for row in rows:
        if isinstance(row, str):
            row = {"name": row}
        if not isinstance(row, dict) or not row.get("name"):
            raise ValueError("each package row needs a name")
        name = str(row["name"]).strip()
        _validate_name(name, language)
        raw_version = row.get("version")
        version = str(raw_version).strip() if raw_version not in (None, "") else None
        if version is not None:
            _validate_version(name, version, language)
        if name in specs:
            # Two rows for one package is ambiguous, and picking either silently
            # is how a pin gets lost.
            raise ValueError(f"{name} is listed twice — keep one row per package")
        specs[name] = PackageSpec(name=name, version=version)
    return [specs[name] for name in sorted(specs)]


def set_hash(specs: list[PackageSpec], *, language: str) -> str:
    """The cache/identity key for a package set.

    Over the *declared* spec, not the resolved one: this is what a flow save has
    in hand, and it is what tells us whether resolution is needed at all. The
    resolved lockfile is recorded against it once resolution completes.
    """
    payload = json.dumps(
        {"language": language, "packages": [[s.name, s.version] for s in specs]},
        separators=(",", ":"),
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode()).hexdigest()


class PackagePaths(NamedTuple):
    """Where a built package set lives on this worker.

    `read_roots` is what the sandbox must be allowed to read — passed straight to
    the SEC-D1 confinement rather than assembled there, so adding a language
    cannot accidentally widen the filesystem grant.
    """

    #: Directory to prepend to `sys.path` (Python), or None.
    python_path: str | None = None
    #: `DENO_DIR` holding the cached npm modules (JavaScript), or None.
    deno_dir: str | None = None
    read_roots: tuple[str, ...] = ()


class PackageUnavailable(Exception):
    """A declared package set can't be used for this run.

    The message is shown to the person who wrote the step, so it says which of
    the three things went wrong — still resolving, resolution failed, or the
    install itself failed — rather than a generic failure.
    """


class PackageProvider(Protocol):
    """Seam between the sandbox and the package cache (T3.2).

    Implemented in the server (`code_package_store.py`), because building a cache
    entry means a database lookup and a network install — neither of which
    belongs in a node. The runtime only ever asks "give me the paths for this
    set", and gets either paths or a plain-language refusal.
    """

    async def ensure(self, *, workspace_id: str, language: str, set_hash: str) -> PackagePaths:
        """Return the built paths for a `ready` set, building the cache entry on
        a miss. Raises `PackageUnavailable` if the set is not usable."""
        ...
