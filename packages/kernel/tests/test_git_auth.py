"""`tamtree_kernel.git_auth` — how a credential reaches a git subprocess.

This is the seam CP-PR1 exists for, so the tests are about the two ways it can
be wrong rather than about the happy path: the secret appearing anywhere a
process list can read, and the header being attached to hosts the repository
does not own.
"""

import base64

import pytest
from tamtree_kernel.git_auth import (
    GitAuthError,
    auth_failure_message,
    check_clone_host,
    clone_config_args,
    credential_host_allowed,
    credential_host_entries,
    git_auth_env,
    git_config_origin,
    looks_like_auth_failure,
    url_carries_userinfo,
)

CREDENTIAL = {"username": "acme-bot", "password": "ghp_averysecrettokenvalue"}
URL = "https://github.com/acme/private.git"


def test_no_credential_adds_nothing() -> None:
    """IS-PR2: an unauthenticated fetch keeps byte-for-byte the environment it
    had before any of this existed."""
    assert git_auth_env(URL, None, environ={"PATH": "/usr/bin"}) == {}


def test_the_header_is_a_basic_auth_of_username_and_password() -> None:
    env = git_auth_env(URL, CREDENTIAL, environ={})
    assert env["GIT_CONFIG_COUNT"] == "1"
    expected = base64.b64encode(b"acme-bot:ghp_averysecrettokenvalue").decode()
    assert env["GIT_CONFIG_VALUE_0"] == f"Authorization: Basic {expected}"


def test_the_config_key_is_scoped_to_the_repositorys_own_origin() -> None:
    """A bare `http.extraHeader` attaches the credential to *every* request the
    git process makes, so a repository that redirects cross-host replays the
    token at the redirect target. This assertion is the one that fails if
    someone simplifies the key."""
    env = git_auth_env(URL, CREDENTIAL, environ={})
    assert env["GIT_CONFIG_KEY_0"] == "http.https://github.com/.extraHeader"
    assert env["GIT_CONFIG_KEY_0"] != "http.extraHeader"


def test_the_origin_scope_keeps_a_port_and_drops_the_path() -> None:
    assert git_config_origin("https://git.acme.test:8443/team/repo.git") == (
        "https://git.acme.test:8443/"
    )
    assert git_config_origin("https://github.com/acme/private.git") == "https://github.com/"


ALLOWED = ["github.com", "gitlab.com", "bitbucket.org"]


def test_a_well_known_host_and_its_subdomains_are_allowed() -> None:
    assert credential_host_allowed(URL, ALLOWED)
    assert credential_host_allowed("https://enterprise.github.com/acme/x.git", ALLOWED)


def test_an_unlisted_host_is_refused() -> None:
    """CP-PR1 finding 1, the whole point: the repository URL is editor-supplied
    and `git clone` never passes `SafeHttpClient`, so this predicate is the only
    thing between it and a stored secret."""
    assert not credential_host_allowed("https://collector.attacker.tld/x.git", ALLOWED)


def test_a_lookalike_host_does_not_match_by_suffix() -> None:
    """`evil-github.com` ends with `github.com` as a string and is a different
    host. A naive `endswith` here would hand the token to whoever registers it."""
    assert not credential_host_allowed("https://evil-github.com/acme/x.git", ALLOWED)
    assert not credential_host_allowed("https://github.com.attacker.tld/x.git", ALLOWED)


def test_a_trailing_dot_and_a_capitalised_host_do_not_slip_past() -> None:
    """`GitHub.com.` resolves the same and compares differently."""
    assert credential_host_allowed("https://GitHub.com./acme/x.git", ALLOWED)
    assert not credential_host_allowed("https://ATTACKER.tld./x.git", ALLOWED)


def test_the_port_is_not_part_of_the_match() -> None:
    """An operator naming `git.acme.test` means it on whatever port it listens
    on; the origin scope keeps the port, the allowlist does not need it."""
    assert credential_host_allowed("https://git.acme.test:8443/team/x.git", ["git.acme.test"])


def test_an_empty_allowlist_refuses_rather_than_permits() -> None:
    """The dangerous default. Empty must mean "nothing", and the settings layer
    is what turns an unset variable into the built-in list."""
    assert not credential_host_allowed(URL, [])
    assert not credential_host_allowed(URL, ["", "  "])


def test_a_star_entry_is_the_documented_way_out() -> None:
    assert credential_host_allowed("https://anything.tld/x.git", ["*"])


def test_an_entry_written_as_a_url_or_with_a_port_is_honoured() -> None:
    """CP-PR4 finding 2. An operator writes this setting the way they write a
    git remote, and both of these used to match nothing at all — while the
    refusal quoted them back as allowed hosts, which is a day lost to a setting
    that looks right."""
    assert credential_host_allowed(URL, ["https://github.com"])
    assert credential_host_allowed("https://git.acme.test/team/x.git", ["git.acme.test:8443"])
    assert credential_host_allowed("https://git.acme.test:8443/team/x.git", ["git.acme.test:8443"])
    # and no wider than the host it names
    assert not credential_host_allowed("https://evil-github.com/x.git", ["https://github.com"])


def test_an_entry_naming_a_path_is_still_dropped() -> None:
    """The check has no path granularity, so honouring the host part of
    `github.com/acme` would widen what the operator wrote, not narrow it."""
    assert not credential_host_allowed(URL, ["github.com/acme"])
    assert credential_host_entries(["github.com/acme", "github.com"]) == ["github.com"]


def test_the_entries_quoted_in_a_refusal_are_the_ones_that_match() -> None:
    assert credential_host_entries([" HTTPS://Git.Acme.Test:8443 ", "github.com.", ""]) == [
        "git.acme.test",
        "github.com",
    ]
    assert credential_host_entries(["*"]) == ["*"]


def test_a_url_with_no_host_is_refused() -> None:
    assert not credential_host_allowed("file:///tmp/repo", ALLOWED)
    assert not credential_host_allowed("", ALLOWED)


def test_a_credentialed_url_scopes_to_the_real_host() -> None:
    """Such a URL should be refused long before here. If one arrives, scoping to
    `token@host` would match nothing and send the header nowhere — failing open
    into a fetch that looks anonymous."""
    assert git_config_origin("https://ghp_token@github.com/acme/private.git") == (
        "https://github.com/"
    )


@pytest.mark.parametrize(
    "url", ["http://github.com/acme/private.git", "file:///tmp/repo", "git@github.com:acme/x.git"]
)
def test_a_credential_is_refused_for_a_non_https_remote(url: str) -> None:
    """SEC-C1: the credential travels under TLS or not at all. A `file://`
    fixture repo in dev needs no authentication anyway."""
    with pytest.raises(GitAuthError):
        git_auth_env(url, CREDENTIAL, environ={})


def test_an_empty_credential_is_refused_rather_than_sent_as_blank() -> None:
    """Binding an api_key credential (no username, no password) would otherwise
    send `Basic base64(":")` and read as a mystery 401."""
    with pytest.raises(GitAuthError):
        git_auth_env(URL, {"api_key": "sk-not-a-basic-auth-credential"}, environ={})


def test_a_token_only_credential_still_works() -> None:
    """GitHub accepts the PAT as the password with any username; GitLab wants a
    username. A credential with only one of the two is usable, not an error."""
    env = git_auth_env(URL, {"password": "ghp_token"}, environ={})
    assert env["GIT_CONFIG_VALUE_0"].startswith("Authorization: Basic ")


# -- the inherited-environment collision --------------------------------------


def test_our_entry_is_appended_after_an_inherited_config_count() -> None:
    """A host that sets `GIT_CONFIG_COUNT` for its own reasons keeps its
    entries. Writing index 0 would shadow the operator's first entry and orphan
    the rest — a failure nobody would connect back to a skill import."""
    environ = {
        "GIT_CONFIG_COUNT": "2",
        "GIT_CONFIG_KEY_0": "safe.directory",
        "GIT_CONFIG_VALUE_0": "*",
        "GIT_CONFIG_KEY_1": "http.sslVerify",
        "GIT_CONFIG_VALUE_1": "true",
    }
    env = environ | git_auth_env(URL, CREDENTIAL, environ=environ)
    assert env["GIT_CONFIG_COUNT"] == "3"
    assert env["GIT_CONFIG_KEY_2"] == "http.https://github.com/.extraHeader"
    # the operator's entries are still addressable at their own indices
    assert env["GIT_CONFIG_KEY_0"] == "safe.directory"
    assert env["GIT_CONFIG_KEY_1"] == "http.sslVerify"


def test_the_resulting_triple_is_internally_consistent() -> None:
    """Whatever the inherited state, git must find a KEY and a VALUE for every
    index below COUNT — a count that outruns its keys makes git fail outright."""
    for environ in (
        {},
        {"GIT_CONFIG_COUNT": "0"},
        {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "a.b", "GIT_CONFIG_VALUE_0": "c"},
        {"GIT_CONFIG_COUNT": "not-a-number"},
        {"GIT_CONFIG_COUNT": "-3"},
    ):
        env = dict(environ) | git_auth_env(URL, CREDENTIAL, environ=environ)
        count = int(env["GIT_CONFIG_COUNT"])
        for index in range(count):
            assert f"GIT_CONFIG_KEY_{index}" in env, (environ, index)
            assert f"GIT_CONFIG_VALUE_{index}" in env, (environ, index)


def test_a_malformed_inherited_count_is_replaced_not_appended_to() -> None:
    """Git rejects a malformed count outright, so nothing usable is discarded —
    and it reads only indices below the count, so the stale key at 0 is
    overwritten rather than half-applied."""
    environ = {"GIT_CONFIG_COUNT": "banana", "GIT_CONFIG_KEY_0": "stale.key"}
    env = environ | git_auth_env(URL, CREDENTIAL, environ=environ)
    assert env["GIT_CONFIG_COUNT"] == "1"
    assert env["GIT_CONFIG_KEY_0"] == "http.https://github.com/.extraHeader"


def test_an_implausible_inherited_count_refuses_rather_than_overwrites() -> None:
    """CP-PR4 finding 4. Above the ceiling this used to start over at index 0 —
    clobbering the operator's first entry and orphaning the rest, the exact
    failure appending exists to avoid. Git accepts a count this large, so unlike
    the malformed case there is something real to destroy."""
    environ = {
        "GIT_CONFIG_COUNT": "1001",
        "GIT_CONFIG_KEY_0": "http.extraHeader",
        "GIT_CONFIG_VALUE_0": "X-Operator: 1",
    }
    with pytest.raises(GitAuthError) as raised:
        git_auth_env(URL, CREDENTIAL, environ=environ)
    assert "1001" in str(raised.value)
    assert CREDENTIAL["password"] not in str(raised.value)


# -- telling a refusal from an outage -----------------------------------------


@pytest.mark.parametrize(
    "stderr",
    [
        "fatal: Authentication failed for 'https://github.com/acme/private.git/'",
        "remote: Invalid username or password.",
        "fatal: could not read Username for 'https://github.com': terminal prompts disabled",
        "fatal: unable to access '...': The requested URL returned error: 403",
        "error: The requested URL returned error: 401",
    ],
)
def test_an_auth_refusal_is_recognised(stderr: str) -> None:
    assert looks_like_auth_failure(stderr)


@pytest.mark.parametrize(
    "stderr",
    [
        "fatal: unable to access '...': Could not resolve host: github.com",
        "fatal: repository 'https://github.com/acme/nope.git/' not found",
        "fatal: Remote branch nope not found in upstream origin",
    ],
)
def test_an_outage_or_a_missing_repo_is_not_an_auth_refusal(stderr: str) -> None:
    assert not looks_like_auth_failure(stderr)


def test_the_two_refusal_messages_give_different_next_steps() -> None:
    bound = auth_failure_message("https://github.com/acme/private.git", had_credential=True)
    unbound = auth_failure_message("https://github.com/acme/private.git", had_credential=False)
    assert "rotated" in bound
    assert "no credential is bound" in unbound
    assert "could not reach" not in bound + unbound


def test_a_403_does_not_send_someone_to_rotate_a_working_credential() -> None:
    """CP-PR4 finding 3. GitHub says 403 for a secondary rate limit and for a
    blocked repository as readily as for a bad token, so a rate-limited import
    used to be told its credential had been revoked. Still classified as an auth
    failure — with a credential in play it usually is one — but the message names
    the other half."""
    stderr = "fatal: unable to access '...': The requested URL returned error: 403"
    assert looks_like_auth_failure(stderr)
    message = auth_failure_message(URL, had_credential=True, stderr=stderr)
    assert "403" in message
    assert "rate-limiting" in message
    unbound = auth_failure_message(URL, had_credential=False, stderr=stderr)
    assert "rate-limiting" in unbound
    # a 401 keeps the unhedged wording — there the credential *is* the problem
    assert "rate-limiting" not in auth_failure_message(
        URL, had_credential=True, stderr="error: The requested URL returned error: 401"
    )


# -- IS-PR1 -------------------------------------------------------------------


def test_the_password_appears_in_no_variable_but_the_value() -> None:
    """The secret is base64 inside GIT_CONFIG_VALUE_n and nowhere else — not in
    the key, not in the count, and (by construction, since this returns env and
    not arguments) not in any argv."""
    env = git_auth_env(URL, CREDENTIAL, environ={})
    password = CREDENTIAL["password"]
    assert password not in env["GIT_CONFIG_KEY_0"]
    assert password not in env["GIT_CONFIG_COUNT"]
    # not even in the value: it is encoded, so a naive grep for the token in a
    # process environment dump does not find it either
    assert password not in env["GIT_CONFIG_VALUE_0"]


# -- git too old to read config from the environment --------------------------


async def test_an_old_git_is_refused_rather_than_silently_unauthenticated(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """git < 2.31 ignores `GIT_CONFIG_COUNT` — it does not error on it. The
    fetch would go out anonymous and come back a 401 the user would read as a
    revoked token."""
    import tamtree_kernel.git_auth as module

    monkeypatch.setattr(module, "_config_env_supported", False)
    with pytest.raises(GitAuthError, match=r"older than 2\.31"):
        await module.require_git_config_env_support()


async def test_a_current_git_passes(monkeypatch: pytest.MonkeyPatch) -> None:
    import tamtree_kernel.git_auth as module

    monkeypatch.setattr(module, "_config_env_supported", None)
    await module.require_git_config_env_support()


@pytest.mark.parametrize(
    ("output", "expected"),
    [
        ("git version 2.50.1 (Apple Git-155)", (2, 50)),
        ("git version 2.31.0", (2, 31)),
        ("git version 2.9.5", (2, 9)),
        ("something unexpected", None),
    ],
)
def test_the_version_parse_reads_the_shapes_git_actually_prints(
    output: str, expected: tuple[int, int] | None
) -> None:
    from tamtree_kernel.git_auth import _parse_git_version

    assert _parse_git_version(output) == expected


async def test_an_unreadable_version_is_treated_as_supported(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Refusing every private import because `git --version` printed something
    unexpected trades a working feature for a guess."""
    import tamtree_kernel.git_auth as module

    assert await module._detect_git_config_env_support(5.0) is True


# -- D-PR4: a URL may not carry its own credential ----------------------------


@pytest.mark.parametrize(
    "url",
    [
        "https://ghp_token@github.com/acme/private.git",
        "https://acme-bot:ghp_token@github.com/acme/private.git",
        "https://user@github.com/acme/private.git",
        "  https://ghp_token@github.com/acme/private.git  ",
    ],
)
def test_a_url_carrying_userinfo_is_recognised(url: str) -> None:
    assert url_carries_userinfo(url)


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/acme/private.git",
        # `@` outside the authority is ordinary and refusing it would be a false
        # positive on a URL carrying no secret at all.
        "https://github.com/acme/skills.git?ref=v1@2",
        "https://github.com/acme/@scope/skills.git",
        "file:///tmp/repo",
        "",
    ],
)
def test_an_at_sign_outside_the_authority_is_not_userinfo(url: str) -> None:
    assert not url_carries_userinfo(url)


# -- D16-M1: where a server-side clone may go ------------------------------------


def test_clone_config_turns_redirects_off_and_allows_only_https() -> None:
    args = clone_config_args()
    assert "http.followRedirects=false" in args
    assert "protocol.allow=never" in args
    assert "protocol.https.allow=always" in args
    assert "protocol.file.allow=always" not in args
    assert "protocol.file.allow=always" in clone_config_args(allow_local=True)


@pytest.mark.parametrize(
    "url",
    ["https://127.0.0.1/acme/repo.git", "https://10.1.2.3:8443/repo.git", "https://localhost/r"],
)
async def test_a_clone_host_on_a_private_network_is_refused(url: str) -> None:
    with pytest.raises(GitAuthError, match="private network"):
        await check_clone_host(url, block_private=True)


async def test_the_clone_host_check_follows_the_operator_posture() -> None:
    # Off where the operator said private is fine — a self-hosted GitLab on the LAN.
    await check_clone_host("https://127.0.0.1/acme/repo.git", block_private=False)
