"""The gate between `uv build` and an index.

This repo is a uv workspace with eleven `tamtree-*` packages in it, and
`uv build --all-packages` writes every one of them into a single `dist/`. One
`uv publish dist/*` would therefore claim eleven names on PyPI in a single
command — and a name+version on PyPI can never be reused, not even after a
delete. That is the failure this gate exists for, and it is not one a build
failure would catch: the build would be perfectly green.

D4 makes the whole product Apache-2.0, so unlike the runtime repo's gate
(D-RT7 option C) the question here is not *may* a package publish — it is
*which package are we publishing right now*. Only `tamtree-sdk` is: it is the
kernel the App Runtime agent installs so that a Code step produces byte-identical
output through either driver (D16, §17.6), which is what makes the two-repo split
a versioned dependency rather than a fork. The others are the application; nobody
installs them from an index.

Four conditions, checked at the door:

1. **Only the named package is in the publish directory.** The list here is the
   same decision as `PUBLIC_PACKAGES` in the Makefile, and a test asserts the
   two agree.
2. **The wheel is installable by someone who is not us** — no dependency on a
   workspace sibling, and no `[tool.uv.sources]` redirecting one.
3. **The version is the contract version.** `tamtree-sdk` publishes under
   `CONTRACTS_VERSION` and nothing else; see the note in its `pyproject.toml`.
4. **That version is not already on the index.** The one irreversible mistake
   is re-publishing a number, so ask before uploading rather than after.

Usage:
    python scripts/check_publish.py                    # conditions 1-3
    python scripts/check_publish.py --check-index      # and ask PyPI (4)
    python scripts/check_publish.py --check-index --index-url https://test.pypi.org/pypi

Exit 0 means the wheels may be uploaded. Anything else names what stopped it.
"""

from __future__ import annotations

import argparse
import re
import tomllib
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[1]

# The one package that is published from this repo, and the reason is in the
# module docstring. A package joins this list by someone deciding it should be
# installable from an index — not by being written.
PUBLISHABLE = ("tamtree-sdk",)

_PACKAGE_DIRS = {"tamtree-sdk": Path("packages/sdk")}

_PYPI_JSON = "https://pypi.org/pypi"


@dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    detail: str


def _toml(path: Path) -> dict[str, Any]:
    return tomllib.loads((_ROOT / path).read_text(encoding="utf-8"))


def _contract_version() -> str:
    """`CONTRACTS_VERSION`, read the way hatchling reads it at build time."""
    source = _toml(_PACKAGE_DIRS["tamtree-sdk"] / "pyproject.toml")["tool"]["hatch"]["version"]
    text = (_ROOT / _PACKAGE_DIRS["tamtree-sdk"] / source["path"]).read_text(encoding="utf-8")
    found = re.search(source["pattern"], text)
    if found is None:
        raise SystemExit("check-publish: hatch's version pattern does not match _version.py")
    version = found.group("version")
    assert isinstance(version, str)
    return version


def check_only_the_named_package(dist: Path) -> Check:
    """What is actually sitting in the directory we are about to upload.

    The gate reads the built artifacts rather than the workspace, because the
    workspace is not what `uv publish` uploads.
    """
    if not dist.is_dir():
        return Check("publish directory", False, f"{dist} does not exist — run `make wheels` first")
    artifacts = sorted(p.name for p in dist.iterdir() if p.suffix in {".whl", ".gz"})
    if not artifacts:
        return Check("publish directory", False, f"{dist} is empty")

    allowed = {name.replace("-", "_") for name in PUBLISHABLE}
    strangers = [name for name in artifacts if name.split("-")[0] not in allowed]
    if strangers:
        return Check(
            "publish directory",
            False,
            f"{dist} holds {', '.join(strangers)}, which is not in {sorted(PUBLISHABLE)}. "
            "Publishing from a directory that also holds the application packages is the "
            "one mistake with no undo; build the public half into a directory of its own.",
        )
    return Check("publish directory", True, f"{', '.join(artifacts)} — and nothing else")


def check_installable_by_a_stranger() -> Check:
    members = _toml(Path("pyproject.toml"))["tool"]["uv"]["workspace"]["members"]
    sibling_names = {
        _toml(Path(member) / "pyproject.toml")["project"]["name"] for member in members
    }

    problems: list[str] = []
    for name in PUBLISHABLE:
        package = _toml(_PACKAGE_DIRS[name] / "pyproject.toml")
        requires = list(package["project"].get("dependencies", []))
        for extra in package["project"].get("optional-dependencies", {}).values():
            requires.extend(extra)
        for requirement in requires:
            required = re.split(r"[\[<>=!~;\s]", requirement, maxsplit=1)[0]
            if required in sibling_names:
                problems.append(f"{name} depends on the workspace sibling {required}")
        if package.get("tool", {}).get("uv", {}).get("sources"):
            problems.append(f"{name} has [tool.uv.sources], which does not survive the wheel")

    if problems:
        return Check(
            "installable",
            False,
            "; ".join(problems)
            + ". A published wheel is resolved from an index by someone with no checkout; "
            "anything resolved from this repo makes it uninstallable for them.",
        )
    return Check("installable", True, "no workspace siblings and no local sources")


def check_version_is_the_contract_version() -> Check:
    package = _toml(_PACKAGE_DIRS["tamtree-sdk"] / "pyproject.toml")["project"]
    if "version" in package:
        return Check(
            "one version",
            False,
            "packages/sdk/pyproject.toml declares a literal `version`. tamtree-sdk publishes "
            "under CONTRACTS_VERSION; a second version line on the same artifact is a number "
            "nobody maintains and everybody reads.",
        )
    return Check(
        "one version", True, f"tamtree-sdk publishes as {_contract_version()} (CONTRACTS_VERSION)"
    )


def check_not_already_published(index_url: str) -> Check:
    version = _contract_version()
    url = f"{index_url.rstrip('/')}/tamtree-sdk/{version}/json"
    try:
        with urllib.request.urlopen(url, timeout=15) as response:
            if response.status == 200:
                return Check(
                    "not yet published",
                    False,
                    f"tamtree-sdk {version} already exists on {index_url}. A version can never "
                    "be re-uploaded, even after a delete — bump CONTRACTS_VERSION instead.",
                )
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return Check("not yet published", True, f"tamtree-sdk {version} is free on {index_url}")
        return Check("not yet published", False, f"{index_url} answered {error.code} for {url}")
    except urllib.error.URLError as error:
        return Check("not yet published", False, f"cannot reach {index_url}: {error.reason}")
    return Check("not yet published", False, f"unexpected reply from {url}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dist",
        default="dist/public",
        help="the directory that will be uploaded (default: dist/public)",
    )
    parser.add_argument(
        "--check-index",
        action="store_true",
        help="also ask the index whether this version already exists (needs network)",
    )
    parser.add_argument(
        "--index-url",
        default=_PYPI_JSON,
        help=f"the JSON API to ask (default: {_PYPI_JSON})",
    )
    args = parser.parse_args(argv)

    checks = [
        check_only_the_named_package(_ROOT / args.dist),
        check_installable_by_a_stranger(),
        check_version_is_the_contract_version(),
    ]
    if args.check_index:
        checks.append(check_not_already_published(args.index_url))

    for check in checks:
        print(f"{'PASS' if check.ok else 'FAIL'}  {check.name}: {check.detail}")

    if all(check.ok for check in checks):
        print("\ncheck-publish: open — these wheels may be uploaded.")
        return 0
    print("\ncheck-publish: CLOSED — nothing uploads until the FAILs above are answered.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
