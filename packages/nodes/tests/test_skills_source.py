"""P9.6 `git` SkillSource (§17.8): shallow-clone fetch over both repo layouts
(skill-per-directory `SKILL.md` and the flat WS7 `skills/` export), ref
checkout, and the https-only guard a server-side fetch must keep."""

import subprocess
from pathlib import Path

import pytest
from tamtree_nodes.skills import (
    ALLOW_LOCAL_URLS_ENV,
    GitSkillSource,
    SkillSourceError,
    _redact,
)

SKILL_MD = """---
name: {name}
description: A test skill.
---

# {name}

Do the thing.
"""


def _git(*args: str, cwd: Path) -> None:
    subprocess.run(
        ["git", "-c", "user.email=test@test", "-c", "user.name=test", *args],
        cwd=cwd,
        check=True,
        capture_output=True,
    )


def _make_repo(root: Path, files: dict[str, str]) -> str:
    """Create a one-commit repo on branch `main`; return its file:// URL."""
    root.mkdir(parents=True, exist_ok=True)
    _git("init", "-q", "-b", "main", ".", cwd=root)
    for relative, content in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    _git("add", "-A", cwd=root)
    _git("commit", "-qm", "init", cwd=root)
    return root.as_uri()


@pytest.fixture
def source() -> GitSkillSource:
    return GitSkillSource(allow_local_urls=True)


async def test_fetch_skill_per_directory_layout(tmp_path: Path, source: GitSkillSource) -> None:
    url = _make_repo(
        tmp_path / "repo",
        {
            "skills/hello/SKILL.md": SKILL_MD.format(name="hello"),
            "skills/other/SKILL.md": SKILL_MD.format(name="other"),
            "README.md": "# not a skill (SKILL.md files win over flat .md)",
        },
    )
    documents = await source.fetch({"url": url})
    assert [d.name for d in documents] == ["hello", "other"]
    assert "name: hello" in documents[0].content_md
    assert documents[0].source_ref == f"{url}@HEAD:skills/hello/SKILL.md"


async def test_fetch_flat_ws7_layout_under_path(tmp_path: Path, source: GitSkillSource) -> None:
    url = _make_repo(
        tmp_path / "repo",
        {
            "skills/alpha.md": SKILL_MD.format(name="alpha"),
            "skills/beta.md": SKILL_MD.format(name="beta"),
        },
    )
    documents = await source.fetch({"url": url, "path": "skills"})
    assert [d.name for d in documents] == ["alpha", "beta"]


async def test_fetch_checks_out_the_named_ref(tmp_path: Path, source: GitSkillSource) -> None:
    root = tmp_path / "repo"
    url = _make_repo(root, {"skills/hello/SKILL.md": SKILL_MD.format(name="hello")})
    _git("checkout", "-qb", "feature", cwd=root)
    (root / "skills" / "hello" / "SKILL.md").write_text(SKILL_MD.format(name="hello-feature"))
    _git("add", "-A", cwd=root)
    _git("commit", "-qm", "feature", cwd=root)
    _git("checkout", "-q", "main", cwd=root)

    main_docs = await source.fetch({"url": url, "ref": "main"})
    feature_docs = await source.fetch({"url": url, "ref": "feature"})
    assert "name: hello\n" in main_docs[0].content_md
    assert "name: hello-feature" in feature_docs[0].content_md
    assert feature_docs[0].source_ref == f"{url}@feature:skills/hello/SKILL.md"


async def test_fetch_stamps_the_head_commit_on_every_document(
    tmp_path: Path, source: GitSkillSource
) -> None:
    """D-SK4: skills in the wild carry no git tags, so the commit SHA is the
    only comparable revision — every document from one fetch shares it."""
    root = tmp_path / "repo"
    url = _make_repo(
        root,
        {
            "skills/hello/SKILL.md": SKILL_MD.format(name="hello"),
            "skills/other/SKILL.md": SKILL_MD.format(name="other"),
        },
    )
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True, text=True
    ).stdout.strip()

    documents = await source.fetch({"url": url})
    assert {d.source_commit for d in documents} == {head}
    assert len(head) == 40


async def test_a_missing_head_sha_does_not_fail_the_fetch(
    tmp_path: Path, source: GitSkillSource, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Best-effort by contract: losing update tracking must never cost the user
    the import itself."""
    url = _make_repo(tmp_path / "repo", {"SKILL.md": SKILL_MD.format(name="hello")})

    async def _no_sha(self: GitSkillSource, dest: Path) -> str | None:
        return None

    monkeypatch.setattr(GitSkillSource, "_head_sha", _no_sha)
    documents = await source.fetch({"url": url})
    assert len(documents) == 1
    assert "name: hello" in documents[0].content_md
    assert documents[0].source_commit is None


async def test_rejects_non_https_urls_by_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(ALLOW_LOCAL_URLS_ENV, raising=False)
    url = _make_repo(tmp_path / "repo", {"SKILL.md": SKILL_MD.format(name="hello")})
    with pytest.raises(SkillSourceError, match="only https://"):
        await GitSkillSource().fetch({"url": url})


async def test_the_dev_env_flag_relaxes_the_local_url_guard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """T13: the registry builds this source with no arguments, so the e2e
    fixture repo has no other way in."""
    monkeypatch.setenv(ALLOW_LOCAL_URLS_ENV, "1")
    monkeypatch.setenv("TAMTREE_ENV", "dev")
    url = _make_repo(tmp_path / "repo", {"skills/hello/SKILL.md": SKILL_MD.format(name="hello")})
    documents = await GitSkillSource().fetch({"url": url})
    assert [d.name for d in documents] == ["hello"]


async def test_the_dev_env_flag_is_refused_under_prod(monkeypatch: pytest.MonkeyPatch) -> None:
    """Loud, not ignored: a flag that quietly does nothing is how a SEC-C1
    posture drifts without anyone noticing."""
    monkeypatch.setenv(ALLOW_LOCAL_URLS_ENV, "1")
    monkeypatch.setenv("TAMTREE_ENV", "prod")
    with pytest.raises(SkillSourceError, match="dev-only"):
        await GitSkillSource().fetch({"url": "https://example.invalid/repo.git"})


async def test_the_prod_refusal_does_not_break_constructing_the_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`Registry._load_entry_point` builds this eagerly while sweeping *every*
    entry-point family, so a raise from `__init__` would fail discovery of all
    of them over one dev flag on one source. Constructing stays quiet; the
    posture it reports is the strict one."""
    monkeypatch.setenv(ALLOW_LOCAL_URLS_ENV, "1")
    monkeypatch.setenv("TAMTREE_ENV", "prod")
    assert GitSkillSource().allow_local_urls is False


async def test_a_prod_misconfiguration_still_refuses_a_local_url(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(ALLOW_LOCAL_URLS_ENV, "1")
    monkeypatch.setenv("TAMTREE_ENV", "prod")
    url = _make_repo(tmp_path / "repo", {"SKILL.md": SKILL_MD.format(name="hello")})
    with pytest.raises(SkillSourceError, match="dev-only"):
        await GitSkillSource().fetch({"url": url})


async def test_an_explicit_argument_still_wins_over_the_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(ALLOW_LOCAL_URLS_ENV, "1")
    assert GitSkillSource(allow_local_urls=False).allow_local_urls is False
    monkeypatch.delenv(ALLOW_LOCAL_URLS_ENV, raising=False)
    assert GitSkillSource(allow_local_urls=True).allow_local_urls is True


async def test_clone_failure_is_a_plain_error(tmp_path: Path, source: GitSkillSource) -> None:
    with pytest.raises(SkillSourceError, match="could not clone"):
        await source.fetch({"url": (tmp_path / "nowhere").as_uri()})


async def test_missing_url_and_bad_path_error(tmp_path: Path, source: GitSkillSource) -> None:
    with pytest.raises(SkillSourceError, match="needs a repository 'url'"):
        await source.fetch({})
    url = _make_repo(tmp_path / "repo", {"skills/a/SKILL.md": SKILL_MD.format(name="a")})
    with pytest.raises(SkillSourceError, match="no directory"):
        await source.fetch({"url": url, "path": "does-not-exist"})
    with pytest.raises(SkillSourceError, match="inside the repository"):
        await source.fetch({"url": url, "path": "../.."})


async def test_repo_without_skills_errors(tmp_path: Path, source: GitSkillSource) -> None:
    url = _make_repo(tmp_path / "repo", {"src/code.py": "print('hi')"})
    with pytest.raises(SkillSourceError, match=r"no SKILL\.md"):
        await source.fetch({"url": url})


def test_redact_strips_userinfo() -> None:
    assert _redact("https://x-token:secret@host/repo.git") == "https://host/repo.git"
    assert _redact("https://host/repo.git") == "https://host/repo.git"


# -- the credential reaches git through the environment, never argv -----------


class _CapturedExec:
    """Stands in for `asyncio.create_subprocess_exec` to capture what the source
    would actually have run.

    Not a mock of git — nothing here asserts what git *does*. It asserts what
    this process hands to it, which is the seam the credential crosses and the
    one place `ps` can read."""

    def __init__(self) -> None:
        self.argv: tuple[str, ...] = ()
        self.env: dict[str, str] = {}

    async def __call__(
        self, *argv: str, env: dict[str, str] | None = None, **kwargs: object
    ) -> object:
        if argv[1:] == ("--version",):
            # the one-off support probe, not the fetch under test
            return _FakeProcess(0, b"git version 2.50.1\n", b"")
        self.argv = argv
        self.env = env or {}
        return _FakeProcess(
            1, b"", b"fatal: Authentication failed for 'https://github.com/acme/x.git/'"
        )


class _FakeProcess:
    def __init__(self, returncode: int, stdout: bytes, stderr: bytes) -> None:
        self.returncode = returncode
        self._stdout = stdout
        self._stderr = stderr

    async def communicate(self) -> tuple[bytes, bytes]:
        return self._stdout, self._stderr


@pytest.fixture
def captured(monkeypatch: pytest.MonkeyPatch) -> _CapturedExec:
    capture = _CapturedExec()
    monkeypatch.setattr("asyncio.create_subprocess_exec", capture)
    return capture


CREDENTIAL = {"username": "acme-bot", "password": "ghp_averysecrettokenvalue"}
PRIVATE_URL = "https://github.com/acme/private.git"


async def test_the_clone_carries_the_credential_in_its_environment_only(
    captured: _CapturedExec,
) -> None:
    source = GitSkillSource(allow_local_urls=False)
    with pytest.raises(SkillSourceError):
        await source.fetch({"url": PRIVATE_URL, "credential": CREDENTIAL})

    assert captured.env["GIT_CONFIG_KEY_0"] == "http.https://github.com/.extraHeader"
    assert captured.env["GIT_CONFIG_VALUE_0"].startswith("Authorization: Basic ")
    # F2, the exposure this workstream closes: `/proc/*/cmdline` and `ps` are
    # world-readable, so nothing secret may appear here
    for argument in captured.argv:
        assert CREDENTIAL["password"] not in argument
        assert "Authorization" not in argument
        assert "extraHeader" not in argument
    # the prompt guards stay — the header is supplied, so a 401 fails instead of
    # hanging on a terminal that is not there
    assert captured.env["GIT_TERMINAL_PROMPT"] == "0"
    assert captured.env["GIT_ASKPASS"] == "true"


async def test_a_clone_without_a_credential_sets_no_git_config(
    captured: _CapturedExec,
) -> None:
    """IS-PR2: the public path's environment is what it always was."""
    source = GitSkillSource(allow_local_urls=False)
    with pytest.raises(SkillSourceError):
        await source.fetch({"url": PRIVATE_URL})
    assert "GIT_CONFIG_COUNT" not in captured.env
    assert "GIT_CONFIG_KEY_0" not in captured.env


async def test_a_rejected_credential_does_not_read_as_a_network_problem(
    captured: _CapturedExec,
) -> None:
    """A rotated or deleted token must not send the user to look at their
    firewall."""
    source = GitSkillSource(allow_local_urls=False)
    with pytest.raises(SkillSourceError, match="rejected the stored credential"):
        await source.fetch({"url": PRIVATE_URL, "credential": CREDENTIAL})

    with pytest.raises(SkillSourceError, match="no credential is bound"):
        await source.fetch({"url": PRIVATE_URL})


async def test_the_credential_is_popped_before_anything_else_reads_the_config(
    captured: _CapturedExec,
) -> None:
    """It must not survive into `_collect`, which builds the `source_ref` that
    gets persisted."""
    source = GitSkillSource(allow_local_urls=False)
    config = {"url": PRIVATE_URL, "credential": CREDENTIAL}
    with pytest.raises(SkillSourceError):
        await source.fetch(config)
    assert "credential" not in config


async def test_a_credential_bound_to_a_local_repository_is_refused(tmp_path: Path) -> None:
    """SEC-C1: the credential travels under TLS or not at all. A dev fixture repo
    reached over `file://` needs no authentication, and quietly dropping the
    binding would be a worse answer than saying so."""
    url = _make_repo(tmp_path / "repo", {"a/SKILL.md": SKILL_MD.format(name="a")})
    source = GitSkillSource(allow_local_urls=True)
    with pytest.raises(SkillSourceError, match="only authenticate an https"):
        await source.fetch({"url": url, "credential": CREDENTIAL})

    # ...and the same repository still fetches fine with no credential bound
    documents = await source.fetch({"url": url})
    assert [document.name for document in documents] == ["a"]


async def test_a_url_carrying_its_own_credential_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """D-PR4, beside the https check so the two read as one policy. The API
    refuses this first with a better message; this is the backstop, and it is
    the layer that would otherwise hand the token to git's command line."""
    monkeypatch.delenv(ALLOW_LOCAL_URLS_ENV, raising=False)
    with pytest.raises(SkillSourceError, match="carries a credential in the URL"):
        await GitSkillSource().fetch({"url": "https://ghp_secrettoken@github.com/acme/x.git"})


async def test_the_refusal_does_not_repeat_the_token_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(ALLOW_LOCAL_URLS_ENV, raising=False)
    with pytest.raises(SkillSourceError) as raised:
        await GitSkillSource().fetch({"url": "https://ghp_secrettoken@github.com/acme/x.git"})
    assert "ghp_secrettoken" not in str(raised.value)


# -- D16-M1: where the clone may go -------------------------------------------


async def test_a_repository_on_a_private_network_is_refused() -> None:
    source = GitSkillSource(allow_local_urls=False, block_private=True)
    with pytest.raises(SkillSourceError, match="private network"):
        await source.fetch({"url": "https://127.0.0.1/acme/skills.git"})


async def test_the_clone_turns_redirects_off(captured: _CapturedExec) -> None:
    source = GitSkillSource(allow_local_urls=False)
    with pytest.raises(SkillSourceError):
        await source.fetch({"url": PRIVATE_URL})
    assert "http.followRedirects=false" in captured.argv
    assert "protocol.allow=never" in captured.argv
    assert captured.argv.index("http.followRedirects=false") < captured.argv.index("clone")
