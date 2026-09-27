"""The gate between `uv build` and an index.

This repo is a uv workspace with eleven `tamtree-*` packages in it, and
`uv build --all-packages` writes every one of them into a single `dist/`. One
`uv publish dist/*` would therefore claim eleven names on PyPI in a single
command — and a name+version on PyPI can never be reused, not even after a
delete. That is the failure this gate exists for, and it is not one a build
failure would catch: the build would be perfectly green.

The question here is not *may* a package publish — it is *which package are we
publishing right now*. D17 answers it: **kernel code is never published**; only
the minimum contracts are, plus the one execution library both drivers must
share. So `tamtree-exec` publishes — the SEC-D1 sandbox and `run_code` the App
Runtime agent installs, so that a Code step produces byte-identical output
through either driver (D16, §17.6). And `tamtree-plugin-sdk` publishes — the
plugin contract, which since P3 of the SDK separation *defines* every name a
plugin uses rather than re-exporting the kernel's. The kernel, `tamtree-kernel`,
never does again; it carries `Private :: Do Not Upload`, which PyPI refuses, as
the backstop under this list.

Five conditions, checked at the door:

1. **Only the named package is in the publish directory.** The list here is the
   same decision as `PUBLIC_PACKAGES` in the Makefile, and a test asserts the
   two agree.
2. **Each wheel holds its own package and nothing else.** A wheel's top-level
   entries are compared with the one import package its distribution declares,
   so a kernel module that strayed into a public wheel — a bad `packages` glob,
   a file moved into the wrong tree — fails here, not after it is on an index
   where it can never be taken back.
3. **The wheel is installable by someone who is not us** — no dependency on a
   workspace sibling, and no `[tool.uv.sources]` redirecting one. One exception,
   and it is told where the release is going: a dependency may be pinned to a
   *rehearsal index* while the publish chain is being exercised end to end, and
   that is correct when the release under way is itself a rehearsal. Published
   to PyPI it is a wheel with an extra nobody can resolve, so the same state
   passes for TestPyPI and fails for PyPI.
4. **The version is a final release.** `N.N.N`, read the way hatchling reads it
   (a literal `version`, or the pattern `[tool.hatch.version]` names). A `.dev`
   or `+local` version is a build of a working tree, not a release, and a
   number spent on one is spent for good.
5. **That version is not already on the index we are about to upload to** —
   unless every file we hold for it is already there byte for byte, in which
   case `uv publish --check-url` skips it. That lets one public package release
   while the other stays at a version already out, without ever putting a
   second artifact under one number.
   The one irreversible mistake is re-publishing a number, so ask before
   uploading rather than after — and ask *the index being uploaded to*. This
   check takes the upload URL and derives the read API from it, rather than
   accepting the two separately: the first version of this gate had a
   `--index-url` beside `uv publish --publish-url`, which meant a TestPyPI
   rehearsal was gated by asking PyPI. It passed, and TestPyPI rejected the
   upload as a duplicate. Two inputs that can disagree about the same thing is
   the shape of mistake this file exists to prevent, so now there is one.

Usage:
    python scripts/check_publish.py                    # conditions 1-4
    python scripts/check_publish.py --check-index      # and ask PyPI (5)
    python scripts/check_publish.py --check-index --publish-url https://test.pypi.org/legacy/

Exit 0 means the wheels may be uploaded. Anything else names what stopped it.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import tomllib
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[1]

# What is published from this repo, and the reason is in the module docstring. A
# package joins this list by someone deciding it should be installable from an
# index — not by being written. The kernel (`tamtree-kernel`) is deliberately absent
# and must stay so (D17).
PUBLISHABLE = ("tamtree-plugin-sdk", "tamtree-exec")

_PACKAGE_DIRS = {
    "tamtree-plugin-sdk": Path("packages/plugin-sdk"),
    "tamtree-exec": Path("packages/exec"),
}

_FINAL_RELEASE = re.compile(r"^\d+\.\d+\.\d+$")

# The upload URL a release actually uses, and the read API that answers for the
# same index. Deriving one from the other is what keeps the gate pointed at the
# index being written to; a host that is not in this table is not guessed at.
_DEFAULT_PUBLISH_URL = "https://upload.pypi.org/legacy/"
# Indexes that are somewhere to rehearse, not somewhere to release from. A
# dependency resolving from one of these is fine in a rehearsal and is a wheel
# nobody else can install in a release.
_REHEARSAL_INDEX_HOSTS = frozenset({"test.pypi.org"})
_JSON_API_FOR = {
    "upload.pypi.org": "https://pypi.org/pypi",
    "pypi.org": "https://pypi.org/pypi",
    "test.pypi.org": "https://test.pypi.org/pypi",
}
_SIMPLE_INDEX_FOR = {
    "upload.pypi.org": "https://pypi.org/simple/",
    "pypi.org": "https://pypi.org/simple/",
    "test.pypi.org": "https://test.pypi.org/simple/",
}


@dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    detail: str


def _toml(path: Path) -> dict[str, Any]:
    return tomllib.loads((_ROOT / path).read_text(encoding="utf-8"))


def version_of(name: str) -> str:
    """A package's version, read the way hatchling reads it at build time: the
    literal `version`, or the file and pattern `[tool.hatch.version]` names."""
    pyproject = _toml(_PACKAGE_DIRS[name] / "pyproject.toml")
    literal = pyproject["project"].get("version")
    if isinstance(literal, str):
        return literal
    source = pyproject["tool"]["hatch"]["version"]
    text = (_ROOT / _PACKAGE_DIRS[name] / source["path"]).read_text(encoding="utf-8")
    found = re.search(source["pattern"], text)
    if found is None:
        raise SystemExit(f"check-publish: {name}'s hatch version pattern matches nothing")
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


def import_package_of(name: str) -> str:
    """The one import package a publishable distribution's wheel declares."""
    wheel = _toml(_PACKAGE_DIRS[name] / "pyproject.toml")["tool"]["hatch"]["build"]["targets"]
    packages = wheel["wheel"]["packages"]
    if len(packages) != 1:
        raise SystemExit(f"check-publish: {name} must ship exactly one package, got {packages}")
    return Path(packages[0]).name


def check_wheel_contents(dist: Path) -> Check:
    """Every public wheel holds its own package, its `.dist-info`, and nothing
    else at its top level (D17 T4.2)."""
    if not dist.is_dir():
        return Check("wheel contents", False, f"{dist} does not exist — run `make wheels` first")
    by_prefix = {name.replace("-", "_"): name for name in PUBLISHABLE}
    wheels = sorted(dist.glob("*.whl"))
    if not wheels:
        return Check("wheel contents", False, f"{dist} holds no wheel")
    problems: list[str] = []
    for wheel in wheels:
        name = by_prefix.get(wheel.name.split("-")[0])
        if name is None:
            continue  # the publish-directory check names it
        package = import_package_of(name)
        with zipfile.ZipFile(wheel) as archive:
            tops = {entry.split("/", 1)[0] for entry in archive.namelist()}
        strays = sorted(t for t in tops if t != package and not t.endswith(".dist-info"))
        if strays:
            problems.append(f"{wheel.name} carries {', '.join(strays)} beside {package}")
    if problems:
        return Check("wheel contents", False, "; ".join(problems))
    return Check("wheel contents", True, f"{len(wheels)} wheel(s), each only its own package")


def _rehearsal_indexes() -> dict[str, str]:
    """Every `[[tool.uv.index]]` in the workspace root that is somewhere to
    rehearse rather than release from, by name."""
    root = _toml(Path("pyproject.toml"))
    return {
        index["name"]: index["url"]
        for index in root.get("tool", {}).get("uv", {}).get("index", [])
        if (urllib.parse.urlparse(index.get("url", "")).hostname or "") in _REHEARSAL_INDEX_HOSTS
    }


def check_installable_by_a_stranger(publish_url: str) -> Check:
    members = _toml(Path("pyproject.toml"))["tool"]["uv"]["workspace"]["members"]
    sibling_names = {
        _toml(Path(member) / "pyproject.toml")["project"]["name"] for member in members
    }
    rehearsal = _rehearsal_indexes()

    problems: list[str] = []
    pinned: dict[str, str] = {}
    for name in PUBLISHABLE:
        package = _toml(_PACKAGE_DIRS[name] / "pyproject.toml")
        requires = list(package["project"].get("dependencies", []))
        for extra in package["project"].get("optional-dependencies", {}).values():
            requires.extend(extra)
        for requirement in requires:
            required = re.split(r"[\[<>=!~;\s]", requirement, maxsplit=1)[0]
            if required in sibling_names:
                problems.append(f"{name} depends on the workspace sibling {required}")
        for source, spec in package.get("tool", {}).get("uv", {}).get("sources", {}).items():
            if isinstance(spec, dict) and spec.get("index") in rehearsal:
                pinned[source] = rehearsal[spec["index"]]
            else:
                problems.append(
                    f"{name} redirects {source} through [tool.uv.sources], "
                    "which does not survive the wheel"
                )

    if problems:
        return Check(
            "installable",
            False,
            "; ".join(problems)
            + ". A published wheel is resolved from an index by someone with no checkout; "
            "anything resolved from this repo makes it uninstallable for them.",
        )
    if pinned:
        listing = ", ".join(f"{name} -> {url}" for name, url in sorted(pinned.items()))
        host = urllib.parse.urlparse(publish_url).hostname or publish_url
        if host in _REHEARSAL_INDEX_HOSTS:
            return Check(
                "installable",
                True,
                f"rehearsal: {listing}, and this release publishes to {host} — consistent. "
                "The same state fails the moment the target is a real index.",
            )
        return Check(
            "installable",
            False,
            f"{listing}. This release publishes to {host}, where nobody can resolve a "
            "dependency that exists only on a rehearsal index. Remove the ⛔ scaffold in "
            "the package's pyproject.toml and the workspace root, or publish that dependency "
            "to the index you are releasing to first.",
        )
    return Check("installable", True, "no workspace siblings and no local sources")


def check_versions_are_releases() -> Check:
    versions = {name: version_of(name) for name in PUBLISHABLE}
    unreleased = {n: v for n, v in versions.items() if not _FINAL_RELEASE.match(v)}
    if unreleased:
        listing = ", ".join(f"{n} {v}" for n, v in sorted(unreleased.items()))
        return Check(
            "release version",
            False,
            f"{listing}: not N.N.N. A .dev or +local version is a build of a working tree, "
            "and a number spent on an index is spent for good — set the release version first.",
        )
    listing = ", ".join(f"{n} {v}" for n, v in sorted(versions.items()))
    return Check("release version", True, listing)


def json_api_for(publish_url: str) -> str | None:
    """The read API of the index `uv publish` would write to, or None.

    None means "I do not know what answers for this host", and the caller fails
    on it rather than falling back to PyPI — a gate that quietly asks a
    different index than the one being written to is worse than no gate.
    """
    return _JSON_API_FOR.get(urllib.parse.urlparse(publish_url).hostname or "")


def check_url_for(publish_url: str) -> str | None:
    """The simple index `uv publish --check-url` reads to skip identical files."""
    return _SIMPLE_INDEX_FOR.get(urllib.parse.urlparse(publish_url).hostname or "")


def _local_digests(dist: Path, name: str, version: str) -> dict[str, str]:
    prefix = f"{name.replace('-', '_')}-{version}"
    return {
        artifact.name: hashlib.sha256(artifact.read_bytes()).hexdigest()
        for artifact in sorted(dist.glob(f"{prefix}*"))
        if artifact.name.startswith((f"{prefix}-", f"{prefix}.tar.gz"))
    }


def check_not_already_published(publish_url: str, dist: Path = _ROOT / "dist" / "public") -> Check:
    """A version on the index passes only if every file we hold for it is already
    there, byte for byte (same sha256): then `uv publish --check-url` skips it
    and nothing is re-uploaded. That is what lets one public package release
    while the other stays at a version already out. Anything else under an
    existing number — a changed file, a file the index does not have — is a
    second artifact under one version, and is refused."""
    index_url = json_api_for(publish_url)
    if index_url is None:
        return Check(
            "not yet published",
            False,
            f"no JSON API is known for {publish_url}, so this gate cannot tell you whether "
            "the version is already there — and a name+version is never reusable. Add the "
            "host to _JSON_API_FOR in this file, or check by hand and take responsibility "
            "for the answer.",
        )
    free: list[str] = []
    identical: list[str] = []
    for name in PUBLISHABLE:
        version = version_of(name)
        url = f"{index_url.rstrip('/')}/{name}/{version}/json"
        try:
            with urllib.request.urlopen(url, timeout=15) as response:
                release = json.load(response)
        except urllib.error.HTTPError as error:
            if error.code == 404:
                free.append(f"{name} {version}")
                continue
            return Check("not yet published", False, f"{index_url} answered {error.code} for {url}")
        except urllib.error.URLError as error:
            return Check("not yet published", False, f"cannot reach {index_url}: {error.reason}")
        remote = {f["filename"]: f["digests"]["sha256"] for f in release.get("urls", [])}
        local = _local_digests(dist, name, version)
        differs = sorted(f for f, digest in local.items() if remote.get(f) != digest)
        if not local or differs:
            return Check(
                "not yet published",
                False,
                f"{name} {version} already exists on {index_url} and "
                + (f"{', '.join(differs)} differ(s) from it" if local else "no local file matches")
                + ". A version can never be re-uploaded with other bytes, even after a "
                "delete — bump it instead.",
            )
        identical.append(f"{name} {version}")
    parts = []
    if free:
        parts.append(f"{', '.join(free)} free")
    if identical:
        parts.append(f"{', '.join(identical)} already there, identical (skipped on upload)")
    return Check("not yet published", True, f"{'; '.join(parts)} on {index_url}")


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
        "--publish-url",
        default=_DEFAULT_PUBLISH_URL,
        help=(
            "the URL `uv publish` will upload to; the index this gate reads is derived "
            f"from it (default: {_DEFAULT_PUBLISH_URL})"
        ),
    )
    parser.add_argument(
        "--check-url-for",
        metavar="PUBLISH_URL",
        help="print the index `uv publish --check-url` should read for PUBLISH_URL, and exit",
    )
    args = parser.parse_args(argv)
    if args.check_url_for:
        check_url = check_url_for(args.check_url_for)
        if check_url is None:
            print(f"check-publish: no simple index is known for {args.check_url_for}")
            return 1
        print(check_url)
        return 0

    checks = [
        check_only_the_named_package(_ROOT / args.dist),
        check_wheel_contents(_ROOT / args.dist),
        check_installable_by_a_stranger(args.publish_url),
        check_versions_are_releases(),
    ]
    if args.check_index:
        checks.append(check_not_already_published(args.publish_url, _ROOT / args.dist))

    for check in checks:
        print(f"{'PASS' if check.ok else 'FAIL'}  {check.name}: {check.detail}")

    if all(check.ok for check in checks):
        print("\ncheck-publish: open — these wheels may be uploaded.")
        return 0
    print("\ncheck-publish: CLOSED — nothing uploads until the FAILs above are answered.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
