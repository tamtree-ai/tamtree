"""P7.1 (D-K8) `local_volume` — path safety, discovery, and the single-file read.

The containment tests are the point of the file. Every one of them describes an
escape someone will eventually build by accident: a `..` in a configured path, a
symlink planted inside an allowed folder, a root that is itself a link.
"""

from pathlib import Path

import pytest
from tamtree_nodes.local_volume import (
    MAX_VOLUME_FILES,
    LocalVolumeKnowledgeSource,
    parse_volume_roots,
    resolve_within,
)
from tamtree_plugin_sdk.extension_manifest import extension_manifest_of
from tamtree_plugin_sdk.testing import FakeIngestContext


def _ctx() -> FakeIngestContext:
    # `local_volume` children name their own kind, and `emit_child` refuses a
    # kind the instance does not serve — so the fake has to know it serves one.
    return FakeIngestContext(workspace_id="ws-1", kb_id="kb-1", known_kinds=["local_volume"])


# -- roots ---------------------------------------------------------------------


def test_roots_are_parsed_resolved_and_deduped(tmp_path: Path) -> None:
    first = tmp_path / "one"
    second = tmp_path / "two"
    first.mkdir()
    second.mkdir()
    roots = parse_volume_roots(f"{first}:{second}:{first}")
    assert roots == (first.resolve(), second.resolve())


def test_unusable_roots_are_dropped_rather_than_fatal(tmp_path: Path) -> None:
    """A volume that has not mounted yet must not stop the server booting — a
    restart racing a mount is ordinary, an outage is not."""
    good = tmp_path / "good"
    good.mkdir()
    a_file = tmp_path / "a-file.txt"
    a_file.write_text("not a directory")
    roots = parse_volume_roots(f"{good}:relative/path:{tmp_path / 'missing'}:{a_file}: :")
    assert roots == (good.resolve(),)


def test_no_configured_roots_is_the_same_as_unset() -> None:
    assert parse_volume_roots("") == ()
    assert parse_volume_roots("  :  ") == ()


# -- containment ---------------------------------------------------------------


def test_a_path_inside_a_root_resolves(tmp_path: Path) -> None:
    root = tmp_path / "vol"
    (root / "docs").mkdir(parents=True)
    target = root / "docs" / "note.md"
    target.write_text("hello")
    assert resolve_within(target, [root.resolve()]) == target.resolve()


def test_the_root_itself_is_inside_itself(tmp_path: Path) -> None:
    root = tmp_path / "vol"
    root.mkdir()
    assert resolve_within(root, [root.resolve()]) == root.resolve()


def test_traversal_out_of_a_root_is_refused(tmp_path: Path) -> None:
    root = tmp_path / "vol"
    root.mkdir()
    (tmp_path / "secret.txt").write_text("no")
    with pytest.raises(ValueError, match="outside the folders"):
        resolve_within(root / ".." / "secret.txt", [root.resolve()])


def test_a_relative_path_is_refused(tmp_path: Path) -> None:
    root = tmp_path / "vol"
    root.mkdir()
    with pytest.raises(ValueError, match="absolute"):
        resolve_within("docs/note.md", [root.resolve()])


def test_with_no_roots_nothing_resolves(tmp_path: Path) -> None:
    """The unregistered case, asserted anyway: a source instance that somehow
    exists with no roots must refuse everything rather than default to open."""
    with pytest.raises(ValueError, match="not configured to read any folders"):
        resolve_within(tmp_path / "anything", [])


def test_a_symlink_escaping_a_root_is_refused(tmp_path: Path) -> None:
    """The escape the walk actually meets: the link lives inside the volume and
    points out of it, so only *resolving* it catches the escape."""
    root = tmp_path / "vol"
    root.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("secrets")
    link = root / "innocent.txt"
    link.symlink_to(outside)
    with pytest.raises(ValueError, match="outside the folders"):
        resolve_within(link, [root.resolve()])


def test_a_symlink_pointing_inside_a_root_is_allowed(tmp_path: Path) -> None:
    """Resolve-then-contain, not reject-all-symlinks: curated volumes are
    routinely assembled out of links, and the target is what matters."""
    root = tmp_path / "vol"
    (root / "real").mkdir(parents=True)
    target = root / "real" / "note.md"
    target.write_text("hello")
    link = root / "shortcut.md"
    link.symlink_to(target)
    assert resolve_within(link, [root.resolve()]) == target.resolve()


def test_a_root_that_is_itself_a_symlink_still_contains_its_files(tmp_path: Path) -> None:
    """`/data` → `/mnt/data` is a normal deployment. Roots are resolved once at
    parse time precisely so the containment test compares two real paths — an
    unresolved root would match nothing found beneath it."""
    real = tmp_path / "mnt" / "data"
    real.mkdir(parents=True)
    linked_root = tmp_path / "data"
    linked_root.symlink_to(real)
    note = real / "note.md"
    note.write_text("hello")
    roots = parse_volume_roots(str(linked_root))
    assert resolve_within(note, roots) == note.resolve()


# -- discovery -----------------------------------------------------------------


def _volume(tmp_path: Path) -> tuple[LocalVolumeKnowledgeSource, Path]:
    root = tmp_path / "vol"
    root.mkdir()
    return LocalVolumeKnowledgeSource(roots=(root.resolve(),)), root


async def test_a_folder_emits_each_file_as_a_discovered_child(tmp_path: Path) -> None:
    """A mounted archive can be terabytes: enumerating it must not read it."""
    source, root = _volume(tmp_path)
    (root / "sub").mkdir()
    (root / "a.md").write_text("alpha")
    (root / "sub" / "b.txt").write_text("beta")
    ctx = _ctx()

    iterator = await source.fetch({"path": str(root)}, ctx)
    assert [doc async for doc in iterator] == [], "a folder holds no content of its own"

    assert [child.uri for child in ctx.children] == ["a.md", str(Path("sub") / "b.txt")]
    for child in ctx.children:
        assert child.content_ref is None, "discovery must not read the file"
        assert child.source_kind == "local_volume"
    assert ctx.children[0].source_config["path"] == str((root / "a.md").resolve())
    assert "discovering" in ctx.stages


async def test_the_glob_is_the_filter(tmp_path: Path) -> None:
    source, root = _volume(tmp_path)
    (root / "keep.md").write_text("yes")
    (root / "skip.txt").write_text("no")
    ctx = _ctx()

    await source.fetch({"path": str(root), "glob": "**/*.md"}, ctx)
    assert [child.uri for child in ctx.children] == ["keep.md"]


async def test_unindexable_types_are_skipped_and_an_allowlist_overrides(tmp_path: Path) -> None:
    """A bare `**/*` over a folder of JPEGs must not produce chunks of
    replacement characters — but a user naming a type outranks that guess."""
    source, root = _volume(tmp_path)
    (root / "photo.jpg").write_bytes(b"\xff\xd8\xff\xe0binary")
    (root / "notes.md").write_text("text")
    ctx = _ctx()

    await source.fetch({"path": str(root)}, ctx)
    assert [child.uri for child in ctx.children] == ["notes.md"]

    explicit = _ctx()
    await source.fetch({"path": str(root), "mime_allowlist": ["image/jpeg"]}, explicit)
    assert [child.uri for child in explicit.children] == ["photo.jpg"]


async def test_an_escaping_symlink_is_skipped_with_a_warning(tmp_path: Path) -> None:
    """The checkpoint's answer: one stray link must not stop a whole sync, and
    it must not vanish silently either."""
    source, root = _volume(tmp_path)
    outside = tmp_path / "outside.md"
    outside.write_text("secrets")
    (root / "escape.md").symlink_to(outside)
    (root / "fine.md").write_text("ordinary")
    ctx = _ctx()

    await source.fetch({"path": str(root)}, ctx)

    assert [child.uri for child in ctx.children] == ["fine.md"]
    assert any("outside the folders" in warning for warning in ctx.warnings)
    assert "secrets" not in "".join(ctx.warnings), "a warning must not quote what it refused"


async def test_a_symlink_inside_the_root_is_indexed(tmp_path: Path) -> None:
    source, root = _volume(tmp_path)
    (root / "real").mkdir()
    (root / "real" / "note.md").write_text("hello")
    (root / "shortcut.md").symlink_to(root / "real" / "note.md")
    ctx = _ctx()

    await source.fetch({"path": str(root), "glob": "*.md"}, ctx)

    assert [child.uri for child in ctx.children] == [str(Path("real") / "note.md")]
    assert ctx.warnings == []


async def test_oversize_files_are_skipped_with_a_warning(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import tamtree_nodes.local_volume as module

    monkeypatch.setattr(module, "MAX_DOCUMENT_BYTES", 8)
    source, root = _volume(tmp_path)
    (root / "big.md").write_text("x" * 64)
    (root / "small.md").write_text("ok")
    ctx = _ctx()

    await source.fetch({"path": str(root)}, ctx)

    assert [child.uri for child in ctx.children] == ["small.md"]
    assert any("larger than" in warning for warning in ctx.warnings)


async def test_non_regular_entries_are_skipped_in_silence(tmp_path: Path) -> None:
    """Directories and broken links are not documents. Warning about them would
    be noise nobody can act on, which is how a warning field stops being read."""
    source, root = _volume(tmp_path)
    (root / "sub").mkdir()
    (root / "sub" / "a.md").write_text("alpha")
    (root / "broken.md").symlink_to(root / "gone.md")
    ctx = _ctx()

    await source.fetch({"path": str(root)}, ctx)

    assert [child.uri for child in ctx.children] == [str(Path("sub") / "a.md")]
    assert ctx.warnings == []


async def test_discovery_stops_at_the_file_cap(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import tamtree_nodes.local_volume as module

    monkeypatch.setattr(module, "MAX_VOLUME_FILES", 3)
    source, root = _volume(tmp_path)
    for index in range(6):
        (root / f"{index}.md").write_text("x")
    ctx = _ctx()

    await source.fetch({"path": str(root)}, ctx)

    assert len(ctx.children) == 3
    assert any("Stopped after 3 files" in warning for warning in ctx.warnings)


async def test_discovery_order_is_stable(tmp_path: Path) -> None:
    """The parent's content hash folds these URIs (P6.2), so an order that
    depended on the filesystem's would re-ingest a folder nothing changed in."""
    source, root = _volume(tmp_path)
    for name in ("c.md", "a.md", "b.md"):
        (root / name).write_text("x")

    first, second = _ctx(), _ctx()
    await source.fetch({"path": str(root)}, first)
    await source.fetch({"path": str(root)}, second)

    assert [child.uri for child in first.children] == ["a.md", "b.md", "c.md"]
    assert [child.uri for child in first.children] == [child.uri for child in second.children]


# -- the single-file read ------------------------------------------------------


async def test_a_file_is_fetched_directly(tmp_path: Path) -> None:
    """What a discovered child comes back as, and what pointing the source at
    one file does."""
    source, root = _volume(tmp_path)
    note = root / "note.md"
    note.write_text("hello")
    ctx = _ctx()

    iterator = await source.fetch({"path": str(note)}, ctx)
    docs = [doc async for doc in iterator]

    assert len(docs) == 1
    assert docs[0].mime_type == "text/markdown"
    assert ctx.objects[docs[0].content_ref or ""] == b"hello"
    assert ctx.children == [], "a single file discovers nothing"


async def test_a_child_pointing_outside_the_roots_is_refused_at_ingest(tmp_path: Path) -> None:
    """Re-checked on the way back in, not trusted because discovery emitted it:
    a link retargeted between the two must be caught then, not followed."""
    source, _root = _volume(tmp_path)
    outside = tmp_path / "outside.md"
    outside.write_text("secrets")
    with pytest.raises(ValueError, match="outside the folders"):
        await source.fetch({"path": str(outside)}, _ctx())


async def test_a_missing_path_says_so(tmp_path: Path) -> None:
    """Distinct from a containment failure — two problems, two messages."""
    source, root = _volume(tmp_path)
    with pytest.raises(FileNotFoundError):
        await source.fetch({"path": str(root / "gone.md")}, _ctx())


def test_validate_config_refuses_an_escaping_path_before_anything_is_created(
    tmp_path: Path,
) -> None:
    source, root = _volume(tmp_path)
    source.validate_config({"path": str(root / "docs")})  # inside: no exception
    with pytest.raises(ValueError, match="outside the folders"):
        source.validate_config({"path": str(tmp_path / "elsewhere")})
    with pytest.raises(ValueError, match="absolute"):
        source.validate_config({"path": "docs"})


def test_the_manifest_declares_what_the_form_renders(tmp_path: Path) -> None:
    source, _root = _volume(tmp_path)
    manifest = extension_manifest_of(source)
    assert manifest is not None
    assert manifest.name == "local_volume"
    assert manifest.group_label == "Built-in"
    assert {param.name for param in manifest.params} == {"path", "glob", "mime_allowlist"}


def test_the_cap_is_a_real_bound() -> None:
    assert MAX_VOLUME_FILES > 0
