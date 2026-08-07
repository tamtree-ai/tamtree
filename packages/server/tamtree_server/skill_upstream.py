"""Skills v1.1 T6 (D-SK4): has the repository this skill came from moved on?

`git ls-remote` and nothing else. One network call, no clone, no working tree —
cheap enough to run for every git-imported skill on a page load, which is what
makes the throttled check affordable at all.

Repo-level granularity, stated plainly because the UI has to be honest about it:
a moved HEAD means *the repository* changed, not necessarily this skill's file.
The file-level truth costs a clone, so it happens in the preview the user asks
for, not in the background check.

The https-only posture is re-checked here rather than trusted from import time
(IS7). The stored URL is data, and data that decides where the server makes a
network call gets checked at the point of use.
"""

from __future__ import annotations

import asyncio
import os
from urllib.parse import urlsplit, urlunsplit

__all__ = ["UPSTREAM_CHECK_TTL_HOURS", "UpstreamError", "ls_remote", "redact"]

#: How long a stored check stands before an unforced check re-runs it. Skills
#: are not a fast-moving dependency, and the page-load check would otherwise be
#: one network call per skill per visit.
UPSTREAM_CHECK_TTL_HOURS = 24

_TIMEOUT_S = 30.0


class UpstreamError(RuntimeError):
    """A check that failed for a reason worth showing the user."""


def redact(url: str) -> str:
    parts = urlsplit(url)
    if "@" in parts.netloc:
        parts = parts._replace(netloc=parts.netloc.rpartition("@")[2])
    return urlunsplit(parts)


async def ls_remote(
    url: str, ref: str = "", *, allow_local_urls: bool = False, timeout_s: float = _TIMEOUT_S
) -> str | None:
    """The commit a repository's HEAD (or a named branch/tag) points at.

    None when the remote answers but names nothing — a ref that no longer
    exists, which the caller reports as "unknown" rather than as an update."""
    url = url.strip()
    if not url:
        raise UpstreamError("this skill has no repository recorded")
    if not url.startswith("https://") and not allow_local_urls:
        raise UpstreamError(f"only https:// repository URLs are allowed, got {redact(url)!r}")

    refs = [f"refs/heads/{ref}", f"refs/tags/{ref}"] if ref else ["HEAD"]
    env = os.environ | {"GIT_TERMINAL_PROMPT": "0", "GIT_ASKPASS": "true"}
    try:
        process = await asyncio.create_subprocess_exec(
            "git",
            "ls-remote",
            "--",
            url,
            *refs,
            env=env,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
    except FileNotFoundError as error:
        raise UpstreamError("git is not installed on this instance") from error
    try:
        stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout_s)
    except TimeoutError as error:
        process.kill()
        await process.wait()
        raise UpstreamError(f"checking {redact(url)} timed out after {timeout_s:.0f}s") from error
    if process.returncode != 0:
        detail = stderr.decode("utf-8", errors="replace").strip().splitlines()
        raise UpstreamError(
            f"could not reach {redact(url)}" + (f": {detail[-1]}" if detail else "")
        )
    for line in stdout.decode("utf-8", errors="replace").splitlines():
        sha, _, name = line.partition("\t")
        # An annotated tag resolves to the tag object and `^{}` to the commit it
        # points at; the commit is what an import would land on.
        if sha.strip() and not name.strip().endswith("^{}"):
            return sha.strip()
    return None
