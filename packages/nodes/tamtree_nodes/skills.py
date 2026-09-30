"""P9.6 `git` SkillSource (§17.8, WS3/D6) — fetch SKILL.md files from a Git repo.

The first concrete `SkillSource`. `fetch(config)` shallow-clones a repository
and returns every skill markdown file it finds. The source only *fetches*:
the caller (the skills import API) runs each document through the same inline
scan + async `SkillScanWorkflow` as a hand-created skill, so every fetched
skill lands in WS3 quarantine until scanned — the source cannot bypass it
(§17.8 contract note).

config:
    url  — required. Repository URL, `https://` only (SEC-C1 posture: a
           server-side fetch must not reach `file://`, ssh remotes, or local
           paths; tests relax this via ``allow_local_urls``, and a dev instance
           via ``TAMTREE_DEV_SKILL_SOURCE_ALLOW_LOCAL_URLS`` — see
           ``_allow_local_from_env``). A URL carrying its own ``user:token@`` is
           refused: that is what ``credential`` is for (D-PR4).
    ref  — optional branch or tag, passed as ``--branch`` on the shallow clone.
    path — optional subdirectory of the repo to search.
    credential — optional, **server-injected, never client-supplied**: the
           resolved username/password behind the credential the user bound to
           this import. Plumbed through the config because `SkillSource.fetch`
           takes a plain dict and has no host handle, so a source cannot resolve
           a credential itself. Popped before anything else reads the config,
           and reaches git through the environment only (see
           ``tamtree_kernel.git_auth``).

Layout: every ``SKILL.md`` anywhere under ``path`` (skill-per-directory, the
WS3 convention); when the repo carries none, every flat ``*.md`` directly
under ``path`` (the WS7 ``skills/`` export layout, so a `tamtree pull` tree
pushed to Git round-trips).
"""

import asyncio
import os
import shutil
import tempfile
from collections.abc import Mapping
from pathlib import Path
from typing import Any, ClassVar
from urllib.parse import urlsplit, urlunsplit

from tamtree_kernel.git_auth import (
    GitAuthError,
    auth_failure_message,
    check_clone_host,
    clone_config_args,
    git_auth_env,
    looks_like_auth_failure,
    require_git_config_env_support,
    url_carries_userinfo,
)
from tamtree_plugin_sdk.extensions import SkillDocument

__all__ = ["ALLOW_LOCAL_URLS_ENV", "MAX_SKILL_FILES", "GitSkillSource", "SkillSourceError"]

#: Dev-only: let this source clone a `file://` or local-path repository, so an
#: e2e spec can stand a fixture repo up on disk (T13). Refused under
#: `TAMTREE_ENV=prod`, the same discipline `TAMTREE_DEV_PLUGINS_DIR` keeps.
ALLOW_LOCAL_URLS_ENV = "TAMTREE_DEV_SKILL_SOURCE_ALLOW_LOCAL_URLS"

MAX_SKILL_FILES = 200
# Read guard only — the WS3 scan's 64 KB size rule is the real limit; this
# keeps one hostile repo from ballooning the fetch in memory.
MAX_SKILL_FILE_BYTES = 512 * 1024


class SkillSourceError(RuntimeError):
    """A fetch that failed for a reason the caller should show the user."""


def _allow_local_from_env() -> bool:
    """`TAMTREE_DEV_SKILL_SOURCE_ALLOW_LOCAL_URLS=1`, and only off production.

    The registry instantiates this source from its entry point with no
    arguments, so a dev instance has no other way to point an import at a
    fixture repository on disk — and the e2e git-import walk (import →
    upstream check → review → import update) has no reachable https remote it
    can push a second commit to. Reading the flag here rather than adding an
    argument keeps that path identical to production's in every other respect.

    A truthy value under `TAMTREE_ENV=prod` raises rather than being ignored:
    an operator who set it meant something by it, and silently keeping the
    strict guard would hide a misconfiguration that SEC-C1 cares about.
    """
    if os.environ.get(ALLOW_LOCAL_URLS_ENV, "").strip().lower() not in {"1", "true", "yes"}:
        return False
    if os.environ.get("TAMTREE_ENV", "dev").strip().lower() == "prod":
        raise SkillSourceError(
            f"{ALLOW_LOCAL_URLS_ENV} is dev-only and must not be set in production "
            "(SEC-C1): a server-side fetch must not reach local paths"
        )
    return True


def _block_private_from_env() -> bool:
    """`TAMTREE_EGRESS_BLOCK_PRIVATE`, defaulting to on in production — the
    SEC-C1 posture `Settings.egress_block_private_effective` gives the server.
    Read from the environment for the reason `_allow_local_from_env` is: the
    registry builds this source with no arguments, and nodes do not import the
    server's settings."""
    raw = os.environ.get("TAMTREE_EGRESS_BLOCK_PRIVATE", "").strip().lower()
    if raw in {"1", "true", "yes", "on"}:
        return True
    if raw in {"0", "false", "no", "off"}:
        return False
    return os.environ.get("TAMTREE_ENV", "dev").strip().lower() == "prod"


def _redact(url: str) -> str:
    """Strip userinfo (`token@`) from a URL before it lands in any message."""
    parts = urlsplit(url)
    if "@" in parts.netloc:
        parts = parts._replace(netloc=parts.netloc.rpartition("@")[2])
    return urlunsplit(parts)


class GitSkillSource:
    kind: ClassVar[str] = "git"
    name: ClassVar[str] = "git"

    def __init__(
        self,
        *,
        allow_local_urls: bool | None = None,
        block_private: bool | None = None,
        timeout_s: float = 60.0,
    ) -> None:
        # `None` means "ask the environment", and the environment is *not* asked
        # here: `Registry._load_entry_point` constructs this eagerly while
        # sweeping every entry-point family, so a refusal raised from `__init__`
        # would take down discovery of all of them — plugins, nodes and
        # triggers included — over one dev flag set on one source. The
        # misconfiguration is real and still refused; it is refused at `fetch`,
        # where it is this source's failure and nobody else's.
        self._allow_local_urls_override = allow_local_urls
        self._block_private_override = block_private
        self._timeout_s = timeout_s

    @property
    def allow_local_urls(self) -> bool:
        """The posture this source will apply — and it never raises.

        Public because the skills API re-checks the URL scheme itself before
        every update fetch (IS7) and has to apply the *same* posture as the
        source it is about to call, or a test fixture repo would pass one guard
        and fail the other. A prod instance with the dev flag set reads as
        `False`, the strict and safe answer; the loud refusal belongs to `fetch`,
        which is where a read of this can actually reach the network."""
        if self._allow_local_urls_override is not None:
            return self._allow_local_urls_override
        try:
            return _allow_local_from_env()
        except SkillSourceError:
            return False

    def _resolve_block_private(self) -> bool:
        if self._block_private_override is not None:
            return self._block_private_override
        return _block_private_from_env()

    def _resolve_allow_local_urls(self) -> bool:
        """As above, but the prod misconfiguration raises — `fetch` is the point
        of use, and an operator who set the flag should be told they set it."""
        if self._allow_local_urls_override is not None:
            return self._allow_local_urls_override
        return _allow_local_from_env()

    async def fetch(self, config: dict[str, Any]) -> list[SkillDocument]:
        url = str(config.get("url") or "").strip()
        ref = str(config.get("ref") or "").strip()
        subdir = str(config.get("path") or "").strip()
        # Popped, not read: the resolved secret the server injected for a private
        # repository. It never reaches `_collect`, so it cannot end up in a
        # `SkillDocument.source_ref`.
        credential = config.pop("credential", None)
        allow_local_urls = self._resolve_allow_local_urls()
        if not url:
            raise SkillSourceError("the git source needs a repository 'url'")
        if not url.startswith("https://") and not allow_local_urls:
            raise SkillSourceError(
                f"only https:// repository URLs are allowed, got {_redact(url)!r}"
            )
        # D-PR4, beside the https check so the two read as one policy on what a
        # repository URL may be. The API refuses this first and with a better
        # message (it can name the field to use instead); this is the backstop
        # for anything else that reaches the source, and it is the layer that
        # would otherwise hand the token to git's command line.
        if url_carries_userinfo(url):
            raise SkillSourceError(
                f"{_redact(url)} carries a credential in the URL itself — bind a "
                "stored credential to the import instead. A URL like that puts the "
                "secret in git's command line, which is world-readable"
            )

        clone_dir = Path(tempfile.mkdtemp(prefix="tamtree-skill-git-"))
        try:
            await self._clone(url, ref, clone_dir, credential=credential)
            commit = await self._head_sha(clone_dir)
            root = (clone_dir / subdir).resolve() if subdir else clone_dir.resolve()
            if not root.is_relative_to(clone_dir.resolve()):
                raise SkillSourceError(f"'path' must stay inside the repository: {subdir!r}")
            if not root.is_dir():
                raise SkillSourceError(f"the repository has no directory {subdir!r}")
            return self._collect(url, ref, root, commit)
        finally:
            await asyncio.to_thread(shutil.rmtree, clone_dir, ignore_errors=True)

    async def _clone(
        self, url: str, ref: str, dest: Path, *, credential: Mapping[str, str] | None = None
    ) -> None:
        # A non-https URL only gets this far under the dev local-URL flag.
        argv = ["git", *clone_config_args(allow_local=not url.startswith("https://")), "clone"]
        argv += ["--depth", "1", "--single-branch", "--no-tags", "--quiet"]
        if ref:
            argv += ["--branch", ref]
        argv += ["--", url, str(dest)]
        # The credential goes in the environment and never in `argv`: `ps` and
        # `/proc/*/cmdline` are world-readable, so a `token@host` URL here is
        # readable by every other process on the box for the life of the clone.
        # `GIT_TERMINAL_PROMPT`/`GIT_ASKPASS` stay: the header is supplied, so
        # there is nothing to prompt for, and a 401 must fail rather than hang.
        env = os.environ | {
            "GIT_TERMINAL_PROMPT": "0",  # never hang on a credential prompt
            "GIT_ASKPASS": "true",
        }
        try:
            # D16-M1: the URL is editor-supplied and the clone runs on the
            # worker, so where it resolves is checked, not just its scheme.
            await check_clone_host(url, block_private=self._resolve_block_private())
            if credential is not None:
                await require_git_config_env_support()
            env |= git_auth_env(url, credential, environ=os.environ)
        except GitAuthError as error:
            raise SkillSourceError(str(error)) from error
        try:
            process = await asyncio.create_subprocess_exec(
                *argv,
                env=env,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.PIPE,
            )
        except FileNotFoundError as error:
            raise SkillSourceError("git is not installed on this instance") from error
        try:
            _, stderr = await asyncio.wait_for(process.communicate(), timeout=self._timeout_s)
        except TimeoutError as error:
            process.kill()
            await process.wait()
            raise SkillSourceError(
                f"cloning {_redact(url)} timed out after {self._timeout_s:.0f}s"
            ) from error
        if process.returncode != 0:
            message = stderr.decode("utf-8", errors="replace")
            detail = message.strip().splitlines()
            if looks_like_auth_failure(message):
                raise SkillSourceError(
                    auth_failure_message(
                        _redact(url), had_credential=credential is not None, stderr=message
                    )
                    + (f": {detail[-1]}" if detail else "")
                )
            raise SkillSourceError(
                f"could not clone {_redact(url)}"
                + (f" (ref {ref!r})" if ref else "")
                + (f": {detail[-1]}" if detail else "")
            )

    async def _head_sha(self, dest: Path) -> str | None:
        """The commit the clone landed on, for upstream update tracking (D-SK4).

        Best-effort by contract: skills in the wild version themselves in a
        README, not in git tags (the humanizer repo is the reference case), so
        the SHA is the only comparable revision — but failing a whole import
        because `rev-parse` did not answer would trade a working fetch for a
        nice-to-have. Every failure returns None and the ref row records
        "imported before update tracking"."""
        env = os.environ | {"GIT_TERMINAL_PROMPT": "0", "GIT_ASKPASS": "true"}
        try:
            process = await asyncio.create_subprocess_exec(
                "git",
                "-C",
                str(dest),
                "rev-parse",
                "HEAD",
                env=env,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
            )
        except OSError:
            return None
        try:
            stdout, _ = await asyncio.wait_for(process.communicate(), timeout=self._timeout_s)
        except TimeoutError:
            process.kill()
            await process.wait()
            return None
        if process.returncode != 0:
            return None
        sha = stdout.decode("utf-8", errors="replace").strip()
        return sha or None

    def _collect(
        self, url: str, ref: str, root: Path, commit: str | None = None
    ) -> list[SkillDocument]:
        files = sorted(path for path in root.rglob("SKILL.md") if path.is_file())
        flat = not files
        if flat:  # WS7 skills/ export layout: one flat .md per skill
            files = sorted(path for path in root.glob("*.md") if path.is_file())
        if not files:
            raise SkillSourceError("the repository has no SKILL.md or *.md skill files")
        if len(files) > MAX_SKILL_FILES:
            raise SkillSourceError(
                f"the repository has {len(files)} skill files; the limit is {MAX_SKILL_FILES}"
            )
        documents: list[SkillDocument] = []
        for path in files:
            relative = path.relative_to(root).as_posix()
            if path.stat().st_size > MAX_SKILL_FILE_BYTES:
                raise SkillSourceError(f"{relative} is too large to be a skill")
            try:
                content = path.read_text(encoding="utf-8")
            except UnicodeDecodeError as error:
                raise SkillSourceError(f"{relative} is not UTF-8 text") from error
            # Best-effort name — the importer re-derives the real one from the
            # SKILL.md frontmatter before anything is stored.
            name = path.stem if flat or path.parent == root else path.parent.name
            documents.append(
                SkillDocument(
                    name=name,
                    content_md=content,
                    source_ref=f"{_redact(url)}@{ref or 'HEAD'}:{relative}",
                    source_commit=commit,
                )
            )
        return documents
