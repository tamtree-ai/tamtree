"""P14 T7b acceptance: the Media node stitches clips through the curated ffmpeg
runtime, and the whole curated path stays off on hosted (SEC-D3), fails cleanly
when ffmpeg is absent, and caps concurrent renders per workspace (MS4).

Bytes only ever ride the workdir filesystem and the object store, never the graph
state (§6.2): inputs are refs, the output is a ref."""

import asyncio
import shutil
import subprocess
from pathlib import Path

import pytest
from tamtree_nodes.curated import WorkspaceConcurrencyGate
from tamtree_nodes.media import MediaNode
from tamtree_nodes.testing import NodeTestContext
from tamtree_plugin_sdk import Item

_FFMPEG = shutil.which("ffmpeg")
needs_ffmpeg = pytest.mark.skipif(_FFMPEG is None, reason="Media roundtrip needs ffmpeg on PATH")


def _make_clip(path: str, seconds: float = 0.3) -> bytes:
    """Render a tiny self-contained test clip (video + audio) with ffmpeg."""
    subprocess.run(
        [
            _FFMPEG or "ffmpeg",
            "-nostdin",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"testsrc=duration={seconds}:size=320x240:rate=10",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=440:duration={seconds}",
            "-shortest",
            "-pix_fmt",
            "yuv420p",
            path,
        ],
        check=True,
        capture_output=True,
    )
    with open(path, "rb") as handle:
        return handle.read()


async def _ctx_with_clips(
    clips: list[bytes], *, attachment: str = "media", **params: object
) -> NodeTestContext:
    base: dict[str, object] = {
        "preset": "concat",
        "container": "mp4",
        "width": 320,
        "height": 240,
        "fps": 10,
        "include_audio": True,
    }
    base.update(params)
    ctx = NodeTestContext(inputs={"main": []}, params=base)
    items = []
    for i, blob in enumerate(clips):
        ref = await ctx.put_binary(blob, "video/mp4", f"clip{i}.mp4")
        items.append(Item(binary={attachment: ref}))
    ctx._inputs = {"main": items}
    return ctx


def _make_image(path: str, color: str = "red") -> bytes:
    """Render a tiny single-frame PNG with ffmpeg (a stand-in for a
    fal.ai-generated scene image in the topic-to-video workflow)."""
    subprocess.run(
        [
            _FFMPEG or "ffmpeg",
            "-nostdin",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"color=c={color}:s=320x240",
            "-frames:v",
            "1",
            path,
        ],
        check=True,
        capture_output=True,
    )
    with open(path, "rb") as handle:
        return handle.read()


async def _ctx_with_images(
    images: list[bytes], *, attachment: str = "image", **params: object
) -> NodeTestContext:
    base: dict[str, object] = {
        "preset": "slideshow",
        "container": "mp4",
        "width": 320,
        "height": 240,
        "fps": 10,
        "seconds_per_image": 0.5,
    }
    base.update(params)
    ctx = NodeTestContext(inputs={"main": []}, params=base)
    items = []
    for i, blob in enumerate(images):
        ref = await ctx.put_binary(blob, "image/png", f"scene{i}.png")
        items.append(Item(binary={attachment: ref}))
    ctx._inputs = {"main": items}
    return ctx


@needs_ffmpeg
async def test_concat_joins_two_clips_into_one_output_attachment(tmp_path: Path) -> None:
    clips = [_make_clip(str(tmp_path / f"c{i}.mp4")) for i in range(2)]
    ctx = await _ctx_with_clips(clips)
    outputs = await MediaNode().execute(ctx)

    assert list(outputs) == ["main"]
    assert len(outputs["main"]) == 1
    item = outputs["main"][0]
    assert item.binary is not None
    ref = item.binary["media"]
    # §6.2: a ref into the workspace binary namespace, no inline bytes.
    assert ref.storage_key.startswith("ws/")
    assert ref.mime_type == "video/mp4"
    data = await ctx.get_binary(ref)
    assert len(data) > 0
    assert b"ftyp" in data[:64]  # a real MP4 container


@needs_ffmpeg
async def test_concat_without_audio_still_renders(tmp_path: Path) -> None:
    clips = [_make_clip(str(tmp_path / f"c{i}.mp4")) for i in range(2)]
    ctx = await _ctx_with_clips(clips, include_audio=False)
    outputs = await MediaNode().execute(ctx)
    item = outputs["main"][0]
    assert item.binary is not None
    assert len(await ctx.get_binary(item.binary["media"])) > 0


async def test_needs_at_least_two_inputs() -> None:
    ctx = await _ctx_with_clips([b"only-one"])
    with pytest.raises(RuntimeError, match="at least two"):
        await MediaNode().execute(ctx)


@needs_ffmpeg
async def test_slideshow_combines_images_into_one_video(tmp_path: Path) -> None:
    colors = ["red", "green", "blue"]
    images = [_make_image(str(tmp_path / f"s{i}.png"), color) for i, color in enumerate(colors)]
    ctx = await _ctx_with_images(images)
    outputs = await MediaNode().execute(ctx)

    assert len(outputs["main"]) == 1
    ref = outputs["main"][0].binary["media"]  # type: ignore[index]
    assert ref.mime_type == "video/mp4"
    data = await ctx.get_binary(ref)
    assert b"ftyp" in data[:64]


@needs_ffmpeg
async def test_slideshow_accepts_a_single_image(tmp_path: Path) -> None:
    images = [_make_image(str(tmp_path / "solo.png"))]
    ctx = await _ctx_with_images(images)
    outputs = await MediaNode().execute(ctx)
    assert len(await ctx.get_binary(outputs["main"][0].binary["media"])) > 0  # type: ignore[index]


async def test_slideshow_needs_at_least_one_image() -> None:
    ctx = await _ctx_with_images([])
    with pytest.raises(RuntimeError, match="at least one"):
        await MediaNode().execute(ctx)


async def test_named_attachment_absent_is_an_error() -> None:
    ctx = await _ctx_with_clips([b"a", b"b"], attachment="media")
    # ask for an attachment name the items don't carry
    ctx._params["attachment"] = "audio"
    with pytest.raises(RuntimeError, match="no attachment named 'audio'"):
        await MediaNode().execute(ctx)


async def test_hosted_profile_refuses_the_media_node(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TAMTREE_DEPLOYMENT_PROFILE", "hosted")
    ctx = await _ctx_with_clips([b"a", b"b"])
    with pytest.raises(RuntimeError, match="turned off on this deployment"):
        await MediaNode().execute(ctx)


async def test_missing_ffmpeg_reports_a_clean_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TAMTREE_FFMPEG_BIN", raising=False)
    monkeypatch.setattr("tamtree_nodes.ffmpeg.shutil.which", lambda _name: None)
    ctx = await _ctx_with_clips([b"a", b"b"])
    with pytest.raises(RuntimeError, match="needs ffmpeg installed"):
        await MediaNode().execute(ctx)


async def test_workspace_gate_caps_concurrent_renders() -> None:
    # With cap=1, two concurrent slot holders never overlap; a third workspace is
    # independent. Proves the MS4 in-process fairness primitive (decision D-c).
    gate = WorkspaceConcurrencyGate(cap=1)
    active = 0
    peak = 0

    async def render(ws: str) -> None:
        nonlocal active, peak
        async with gate.slot(ws):
            active += 1
            peak = max(peak, active)
            await asyncio.sleep(0.02)
            active -= 1

    await asyncio.gather(render("ws1"), render("ws1"), render("ws1"))
    assert peak == 1  # same workspace serialised

    # A different workspace runs in parallel — the cap is per-workspace.
    seen = 0

    async def render2(ws: str) -> None:
        nonlocal seen
        async with gate.slot(ws):
            seen += 1
            await asyncio.sleep(0.02)

    await asyncio.gather(render2("wsA"), render2("wsB"))
    assert seen == 2
