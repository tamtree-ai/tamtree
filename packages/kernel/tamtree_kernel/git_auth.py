"""Authenticate an https git remote from a stored credential, via the subprocess
environment — never argv.

Git over https *is* HTTP basic auth, so a GitHub/GitLab PAT goes in the password
field and the header is the ordinary one. What is not ordinary is how it reaches
git. The two ways that suggest themselves are both wrong:

* **A credentialed URL** (`https://token@host/repo.git`) puts the secret in
  argv, and `/proc/*/cmdline` and `ps` are world-readable. This is not
  hypothetical — it is what the skills git source did before this module.
* **`git -c http.extraHeader=...`** is argv too, for the same reason.

So: `GIT_CONFIG_COUNT`/`GIT_CONFIG_KEY_n`/`GIT_CONFIG_VALUE_n` in the
environment, which git reads as config without any of it appearing in the
command line.

The key is **scoped to the repository's own origin** — `http.https://host/.
extraHeader`, not a bare `http.extraHeader`. A bare one attaches the credential
to *every* request the git process makes, so a repository that redirects to
another host hands that host the token. Git matches this config by longest URL
prefix; `actions/checkout` scopes it for exactly this reason.

Scoping answers "where may this header follow the request to", and the caller
still chooses the origin — so `credential_host_allowed` answers the other half,
"which origins may receive a stored secret at all". Both are needed: without the
scope a redirect steals the token, and without the allowlist the caller simply
asks for their own host. See CP-PR1 finding 1.

Living in the SDK rather than beside either caller because both need it and
neither may import the other (§20.2 rule 3: the server does not import nodes).
`redact_repo_url` is duplicated across that boundary instead, which is fine for
a four-line rule and is not fine for this one: two copies of the URL scoping is
two chances to get the thing this module exists to get right wrong.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterable, Mapping
from urllib.parse import urlsplit

from tamtree_plugin_sdk.http_client import (
    EgressPolicyError,
    check_egress_host,
    credential_auth_headers,
)

__all__ = [
    "GIT_CREDENTIAL_TYPE",
    "GitAuthError",
    "auth_failure_message",
    "check_clone_host",
    "clone_config_args",
    "credential_host_allowed",
    "credential_host_entries",
    "git_auth_env",
    "git_config_origin",
    "looks_like_auth_failure",
    "require_git_config_env_support",
    "url_carries_userinfo",
]

#: The one credential type this module can turn into git authentication. Git
#: over https *is* HTTP basic auth, so `git_auth_env` builds a `basic_auth`
#: header and nothing else — and a caller that binds some other type would have
#: that type's `password` field sent as one anyway. Exported so the server can
#: refuse the binding at the boundary rather than leave the mismatch to be
#: discovered by the repository host receiving the secret (CP-PR4 finding 1).
GIT_CREDENTIAL_TYPE = "basic_auth"

#: `GIT_CONFIG_COUNT` and friends landed in git 2.31 (March 2021). An older git
#: does not error on them, it **ignores** them — so the fetch would go out
#: unauthenticated and come back a 401 that reads as a rotated token. Refused
#: rather than degraded, and never by falling back to `-c`, which is argv.
_MIN_GIT_VERSION = (2, 31)

#: What git says on stderr when the remote refused the credential rather than
#: failing to answer. Matched so the two can be told apart in the message the
#: user reads: "could not reach" sends someone to look at their network, and a
#: rotated or deleted token is not a network problem.
#:
#: `could not read Username` is the `GIT_TERMINAL_PROMPT=0` shape — the remote
#: asked to authenticate and there was nothing to answer with, which is the
#: no-credential case of the same failure.
_AUTH_FAILURE_MARKERS = (
    "authentication failed",
    "invalid username or password",
    "could not read username",
    "could not read password",
    "terminal prompts disabled",
    "http basic: access denied",
    "the requested url returned error: 401",
)

#: 403 is *not* the same evidence as the markers above. A 401 means "you did not
#: authenticate"; a 403 means "no", and GitHub says it for a secondary rate
#: limit, a blocked or DMCA'd repository and an IP-allowlist miss as readily as
#: for a bad token. Classified as an auth failure — with a credential in play it
#: usually is one, and "could not reach" would be worse advice — but the message
#: names both possibilities instead of telling someone whose only problem is a
#: rate limit to go and rotate a working credential (CP-PR4 finding 3).
_AMBIGUOUS_FAILURE_MARKERS = ("the requested url returned error: 403",)

#: A sane ceiling on an inherited `GIT_CONFIG_COUNT`. Beyond this the value is
#: not a real operator config, and appending to it is not worth the doubt.
_MAX_INHERITED_CONFIG_COUNT = 1000


class GitAuthError(ValueError):
    """A credential that cannot be turned into git authentication."""


def looks_like_auth_failure(stderr: str) -> bool:
    """True when git's stderr says the remote refused us, not that it was
    unreachable."""
    lowered = stderr.lower()
    return any(
        marker in lowered for marker in (*_AUTH_FAILURE_MARKERS, *_AMBIGUOUS_FAILURE_MARKERS)
    )


def auth_failure_message(redacted_url: str, *, had_credential: bool, stderr: str = "") -> str:
    """What to tell the user when a remote refuses the credential.

    The two cases need different next steps, and "could not reach" — which is
    what both used to say — is the right advice for neither. A bound credential
    that stops working is the rotated-or-deleted case; none at all is a private
    repository nobody attached one to.

    `stderr` is git's own output, passed so a 403 can be told apart from a 401:
    see `_AMBIGUOUS_FAILURE_MARKERS`. Optional and defaulting to the 401 wording
    because a caller that has already classified the failure some other way
    should not be forced to invent output it does not have."""
    lowered = stderr.lower()
    if any(marker in lowered for marker in _AMBIGUOUS_FAILURE_MARKERS):
        if had_credential:
            return (
                f"{redacted_url} refused the request (HTTP 403). The stored credential may "
                "have been rotated or revoked — or the host may be rate-limiting, or blocking "
                "this repository. Check the credential, and if it is current, try again in a "
                "few minutes"
            )
        return (
            f"{redacted_url} refused the request (HTTP 403). It may be private, with no "
            "credential bound to this skill — or the host may be rate-limiting. Re-import it "
            "with a credential selected, or try again in a few minutes"
        )
    if had_credential:
        return (
            f"{redacted_url} rejected the stored credential — it may have been "
            "rotated, revoked, or deleted. Update the credential, or re-import "
            "the skill with a current one"
        )
    return (
        f"{redacted_url} requires authentication and no credential is bound to "
        "this skill — re-import it with a credential selected"
    )


def git_config_origin(url: str) -> str:
    """`https://host/` — the URL prefix a git config key is scoped to.

    Scheme and host only, port included when the URL names one. No path: the
    credential belongs to the origin, and scoping it further would simply fail
    to match the repository's sub-requests."""
    parts = urlsplit(url.strip())
    if parts.scheme != "https" or not parts.netloc:
        raise GitAuthError(
            "a credential can only authenticate an https:// repository, "
            f"got scheme {parts.scheme or 'none'!r}"
        )
    # A credentialed URL is refused at import (`url_carries_userinfo`), so one
    # should never arrive here; if it does, scope to the real host rather than
    # to `token@host`, which would silently match nothing and send the header
    # nowhere.
    netloc = parts.netloc.rpartition("@")[2] if "@" in parts.netloc else parts.netloc
    return f"https://{netloc}/"


def clone_config_args(*, allow_local: bool = False) -> list[str]:
    """The `git -c` options every server-side clone runs with (D16-M1).

    Goes between `git` and `clone`. Git follows a redirect on the first request
    by default (`initial`), so a public URL answering `302` to an internal
    address makes *us* issue that request, and none of the checks on the URL we
    were given ever see the one we fetch. Redirects off, and https as the only
    transport — `ext::`, `ssh://` and `git://` are ways to reach a host this
    module never looked at.

    `allow_local` re-admits `file` for the dev fixture-repository flag, and only
    that flag — the callers already refuse it in production.
    """
    args = [
        "-c",
        "http.followRedirects=false",
        "-c",
        "protocol.allow=never",
        "-c",
        "protocol.https.allow=always",
    ]
    if allow_local:
        args += ["-c", "protocol.file.allow=always"]
    return args


async def check_clone_host(url: str, *, block_private: bool) -> None:
    """Refuse a repository whose host resolves into a private network (D16-M1).

    The URL is editor-supplied and the clone runs on our side of the network,
    so an internal git server — or any internal HTTP endpoint, for a blind GET
    and a timing oracle — is one text field away. Same ranges and the same
    `TAMTREE_EGRESS_BLOCK_PRIVATE` posture as `SafeHttpClient`: off where the
    operator has said private is fine (dev, a self-hosted GitLab on the LAN).

    Resolve-then-clone leaves the TOCTOU gap H2 has; routing the clone through
    the egress proxy closes it, once phase 2 has one. Non-https URLs are not
    this function's business: they only get this far under the dev flag.
    """
    if not block_private:
        return
    parts = urlsplit(url.strip())
    if parts.scheme != "https" or not parts.hostname:
        return
    try:
        port = parts.port or 443
    except ValueError as error:
        raise GitAuthError("this repository URL has an invalid port") from error
    try:
        await check_egress_host(parts.hostname, port, block_private=True)
    except EgressPolicyError as error:
        raise GitAuthError(
            "this repository's host could not be checked or is on a private network, "
            "which a server-side clone may not reach"
        ) from error


def url_carries_userinfo(url: str) -> bool:
    """Whether a URL embeds `user@` or `user:password@` in its authority.

    The shape this rejects is `https://ghp_token@github.com/acme/private.git`,
    which is how everyone's first private-repo import is written and which fails
    three ways at once: the token goes into git's argv where `ps` is
    world-readable, the stored `repo_url` is redacted so every later fetch is
    anonymous, and nothing tells the user either of those happened. There is now
    a place to put it (D-PR4), so the URL form is refused rather than quietly
    half-honoured.

    Only the authority is inspected — an `@` in a path or a query is ordinary.
    """
    return "@" in urlsplit(url.strip()).netloc


#: The allowlist entry that means "any host". Spelled out rather than implied by
#: an empty list, because an empty list has to mean the *closed* thing: an
#: operator who clears the setting must not silently reopen the relay below.
ALLOW_ANY_HOST = "*"


def credential_host_allowed(url: str, allowed: Iterable[str]) -> bool:
    """Whether a stored credential may be sent to `url`'s host.

    The rule this exists for: the repository URL is caller-supplied and reaches
    git without passing `SafeHttpClient`, so nothing else on that path constrains
    where the header goes. `git_auth_env` scopes the header to the URL's *own*
    origin, which stops a redirect replaying it — and does nothing at all about a
    caller who simply names their own host to begin with. Without this check an
    editor can read any `basic_auth` secret in the workspace by importing a skill
    from `https://collector.example/x.git`, which the credentials API exists to
    prevent (it is a write-only store: it returns `has_secret`, never `data`).

    Matching is by hostname, ignoring port: an operator naming `git.acme.com`
    means it on 8443 too. An entry matches its own subdomains (`github.com`
    covers `enterprise.github.com`) but never a host that merely ends with the
    same characters — `evil-github.com` does not match `github.com`.
    """
    entries = credential_host_entries(allowed)
    if ALLOW_ANY_HOST in entries:
        return True
    host = (urlsplit(url.strip()).hostname or "").lower().rstrip(".")
    if not host:
        return False
    return any(host == entry or host.endswith(f".{entry}") for entry in entries)


def credential_host_entries(allowed: Iterable[str]) -> list[str]:
    """`allowed` reduced to the hostnames it actually matches on.

    An operator writes the setting the way they write a git remote, so the
    entries arrive as `git.acme.com`, `git.acme.com:8443` and
    `https://git.acme.com` interchangeably — and the first version of this
    compared all three against a port-stripped, scheme-stripped hostname, so the
    last two could never match anything however the URL was written. Worse, the
    422 then quoted the unmatchable entry back as an allowed host, which is a
    day lost to a setting that looks right (CP-PR4 finding 2). Both forms are
    now reduced to the hostname they name.

    Exported so the refusal message can quote *these* rather than the raw
    setting: a host the check will never accept must not be advertised as one it
    will. An entry naming a path (`git.acme.com/acme`) is still dropped — the
    check has no path granularity, and honouring the host part would silently
    widen what the operator wrote rather than narrow it.
    """
    entries: list[str] = []
    for raw in allowed:
        entry = raw.strip().lower()
        if not entry:
            continue
        if entry == ALLOW_ANY_HOST:
            entries.append(entry)
            continue
        # `urlsplit` needs an authority to parse one, and it is what knows about
        # ports and IPv6 brackets. A bare `git.acme.com:8443` would otherwise
        # read as scheme `git.acme.com`.
        candidate = entry if "//" in entry else f"//{entry}"
        parts = urlsplit(candidate)
        if parts.path.strip("/"):
            continue
        host = (parts.hostname or "").rstrip(".")
        if host:
            entries.append(host)
    return entries


def git_auth_env(
    url: str, credential: Mapping[str, str] | None, *, environ: Mapping[str, str]
) -> dict[str, str]:
    """The `GIT_CONFIG_*` variables that authenticate `url`, to merge into a git
    subprocess's environment.

    Empty when there is no credential, so an unauthenticated fetch keeps exactly
    the environment it had before this existed.

    `environ` is the environment being inherited. It is read, not written: a
    host that already sets `GIT_CONFIG_COUNT` for its own reasons has its
    entries left in place and ours **appended** after them. Overwriting index 0
    instead would shadow the operator's first entry and orphan the rest, which
    is the kind of failure nobody connects back to a skill import.
    """
    if credential is None:
        return {}

    username = str(credential.get("username", "")).strip()
    password = str(credential.get("password", ""))
    if not password and not username:
        raise GitAuthError(
            "this credential has no username or password — git over https needs a "
            "basic-auth credential, with a personal access token as the password"
        )

    header = credential_auth_headers(
        GIT_CREDENTIAL_TYPE, {"username": username, "password": password}
    )["Authorization"]
    index = _next_config_index(environ)
    return {
        "GIT_CONFIG_COUNT": str(index + 1),
        f"GIT_CONFIG_KEY_{index}": f"http.{git_config_origin(url)}.extraHeader",
        f"GIT_CONFIG_VALUE_{index}": f"Authorization: {header}",
    }


_config_env_supported: bool | None = None


async def require_git_config_env_support(*, timeout_s: float = 5.0) -> None:
    """Raise unless this instance's git reads config from the environment.

    Called only when a credential is actually in play, and cached for the life
    of the process — an unauthenticated fetch pays nothing and an authenticated
    one pays a `git --version` once. A git too old to read `GIT_CONFIG_COUNT`
    ignores it silently, which would send the fetch out unauthenticated and
    return a 401 the user would read as "my token was revoked".

    An unreadable version is treated as supported: refusing every private import
    because `git --version` printed something unexpected trades a working
    feature for a guess."""
    global _config_env_supported
    if _config_env_supported is None:
        _config_env_supported = await _detect_git_config_env_support(timeout_s)
    if not _config_env_supported:
        raise GitAuthError(
            "this instance's git is older than "
            f"{_MIN_GIT_VERSION[0]}.{_MIN_GIT_VERSION[1]}, which cannot read "
            "credentials from the environment — upgrade git to import from a "
            "private repository"
        )


async def _detect_git_config_env_support(timeout_s: float) -> bool:
    try:
        process = await asyncio.create_subprocess_exec(
            "git",
            "--version",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
    except OSError:
        return True  # git missing entirely is the caller's error to report
    try:
        stdout, _ = await asyncio.wait_for(process.communicate(), timeout=timeout_s)
    except TimeoutError:
        process.kill()
        await process.wait()
        return True
    version = _parse_git_version(stdout.decode("utf-8", errors="replace"))
    return True if version is None else version >= _MIN_GIT_VERSION


def _parse_git_version(output: str) -> tuple[int, int] | None:
    """`git version 2.50.1 (Apple Git-155)` -> `(2, 50)`."""
    for token in output.split():
        parts = token.split(".")
        if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
            return int(parts[0]), int(parts[1])
    return None


def _next_config_index(environ: Mapping[str, str]) -> int:
    """The first free `GIT_CONFIG_KEY_n` slot in an inherited environment.

    A malformed inherited count is treated as absent and ours starts at 0. Git
    would reject the malformed value outright, so nothing usable is discarded —
    and git reads only indices below `GIT_CONFIG_COUNT`, so any higher-numbered
    leftovers are ignored rather than half-applied.

    A count above the ceiling is a different case and **refuses**. Starting over
    at 0 there — which is what this did — would overwrite the operator's entry 0
    and orphan every other one, the exact failure the appending exists to avoid
    (CP-PR4 finding 4). Git itself accepts such a count, so unlike the malformed
    case there is something real to destroy. Refusing costs an implausible
    environment its private imports and says why; the alternative silently
    breaks git config for the whole process.
    """
    raw = str(environ.get("GIT_CONFIG_COUNT", "")).strip()
    if not raw.isdigit():
        return 0
    count = int(raw)
    if count > _MAX_INHERITED_CONFIG_COUNT:
        raise GitAuthError(
            f"the inherited GIT_CONFIG_COUNT is {count}, above this instance's ceiling of "
            f"{_MAX_INHERITED_CONFIG_COUNT} — refusing to authenticate rather than overwrite "
            "the git config already in this environment"
        )
    return count
