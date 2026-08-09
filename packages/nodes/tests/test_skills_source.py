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
