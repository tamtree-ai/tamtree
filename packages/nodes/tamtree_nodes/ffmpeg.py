"""ffmpeg — the first `CuratedBackend` (P14 T7b).

Everything ffmpeg-specific lives here and nowhere else: how to find the binary,
its curated preset(s), and its resource limits. It carries *no* execution logic
— the SEC-D3 gate, input materialization, sandboxed exec, and output collection
all live once in `CuratedCliToolRuntime`. Adding ffmpeg was one small backend
class plus one preset; a second curated tool (image generation, …) is the same
shape and reuses the whole runtime unchanged.

The security model is the preset's `params_model`: every knob is a bounded
int/enum validated *before* `compile` runs, so although a concat builds an
ffmpeg `-filter_complex` string, every value interpolated into it is a validated
integer — never a user-supplied string, never a shell, never a raw filtergraph.
"""

from __future__ import annotations

import os
import shutil
from collections.abc import Mapping, Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from tamtree_nodes.curated import (
    CompiledCommand,
    CuratedCompileError,
    MediaLimits,
    Preset,
    PresetOutput,
)
from tamtree_nodes.runtime_base import MissingRuntime

__all__ = [
    "ConcatParams",
    "ConcatPreset",
    "FfmpegBackend",
    "SlideshowParams",
    "SlideshowPreset",
]

#: Override to point at a specific ffmpeg build; otherwise found on `PATH`.
#: Self-hosted ops requirement (decision F): ffmpeg must be on the worker image.
_FFMPEG_BIN_ENV = "TAMTREE_FFMPEG_BIN"

#: Media resource ceilings (decision E — separate from the code node's config).
_FSIZE_ENV = "TAMTREE_MEDIA_FSIZE"
_TIMEOUT_ENV = "TAMTREE_MEDIA_TIMEOUT_S"
_MEMORY_ENV = "TAMTREE_MEDIA_MEMORY_MB"
_DEFAULT_FSIZE = 512 * 1024 * 1024
_DEFAULT_TIMEOUT_S = 300
_DEFAULT_MEMORY_MB = 1024


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw:
        try:
            return max(1, int(raw))
        except ValueError:
            pass
    return default


def media_limits() -> MediaLimits:
    return MediaLimits(
        fsize_bytes=_env_int(_FSIZE_ENV, _DEFAULT_FSIZE),
        timeout_s=_env_int(_TIMEOUT_ENV, _DEFAULT_TIMEOUT_S),
        memory_mb=_env_int(_MEMORY_ENV, _DEFAULT_MEMORY_MB),
    )


def _ffmpeg_binary() -> str:
    binary = os.environ.get(_FFMPEG_BIN_ENV) or shutil.which("ffmpeg")
    if not binary:
        raise MissingRuntime(
            "The Media node needs ffmpeg installed on the worker — install it so "
            "it is on PATH, or set TAMTREE_FFMPEG_BIN to its location."
        )
    return binary


#: container -> (file extension, video codec, audio codec, mime). Deriving codecs
#: from the container keeps the knob surface small and rules out invalid
#: combinations (e.g. mp4+vp9) by construction — a narrow, safe v1 (decision C).
_CONTAINERS: dict[str, tuple[str, str, str, str]] = {
    "mp4": ("mp4", "libx264", "aac", "video/mp4"),
    "webm": ("webm", "libvpx-vp9", "libopus", "video/webm"),
}


class ConcatParams(BaseModel):
    """Knobs for the concat preset — all bounded ints/enums. This is the security
    boundary: nothing here can carry a shell token or a filtergraph fragment."""

    model_config = ConfigDict(extra="forbid")

    width: int = Field(default=1080, ge=16, le=7680)
    height: int = Field(default=1920, ge=16, le=7680)  # vertical Shorts default
    fps: int = Field(default=30, ge=1, le=120)
    container: Literal["mp4", "webm"] = "mp4"
    include_audio: bool = True


class ConcatPreset:
    """Join N input clips in order, re-encoding each to a common size and fps so
    heterogeneous sources concatenate cleanly. The only curated operation in v1
    (decision C, narrow cut); overlay and audio-mix are additive future presets
    on this same backend — no runtime change."""

    # Plain class attributes (not ClassVar) so `ConcatPreset` structurally
    # satisfies the `Preset` protocol's instance-variable members.
    name: str = "concat"
    params_model: type[BaseModel] = ConcatParams

    def compile(self, *, binary: str, inputs: Sequence[str], params: BaseModel) -> CompiledCommand:
        assert isinstance(params, ConcatParams)  # validated by the runtime
        if len(inputs) < 2:
            raise CuratedCompileError("concat needs at least two input clips")

        ext, vcodec, acodec, mime = _CONTAINERS[params.container]
        w, h, fps, n = params.width, params.height, params.fps, len(inputs)

        argv: list[str] = [binary, "-nostdin", "-y"]
        for path in inputs:
            argv += ["-i", path]

        # Normalize each stream to a common frame, then concat. Every value below
        # is a validated int or a fixed literal — no input string reaches ffmpeg.
        parts: list[str] = [
            f"[{i}:v]scale={w}:{h}:force_original_aspect_ratio=decrease,"
            f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps}[v{i}]"
            for i in range(n)
        ]
        if params.include_audio:
            chain = "".join(f"[v{i}][{i}:a]" for i in range(n))
            parts.append(f"{chain}concat=n={n}:v=1:a=1[outv][outa]")
            maps = ["-map", "[outv]", "-map", "[outa]"]
        else:
            chain = "".join(f"[v{i}]" for i in range(n))
            parts.append(f"{chain}concat=n={n}:v=1:a=0[outv]")
            maps = ["-map", "[outv]"]

        out_rel = f"output.{ext}"
        argv += ["-filter_complex", ";".join(parts), *maps, "-c:v", vcodec]
        if params.include_audio:
            argv += ["-c:a", acodec]
        argv.append(out_rel)

        return CompiledCommand(
            argv=argv,
            output=PresetOutput(attachment="media", rel_path=out_rel, mime=mime),
        )


class SlideshowParams(BaseModel):
    """Knobs for the slideshow preset — same bounded-value discipline as
    `ConcatParams`. No `include_audio`: stills carry no audio stream, so a
    slideshow is silent in v1 (a follow-on preset could mix in a narration or
    music attachment without touching this one)."""

    model_config = ConfigDict(extra="forbid")

    width: int = Field(default=1080, ge=16, le=7680)
    height: int = Field(default=1920, ge=16, le=7680)  # vertical Shorts default
    fps: int = Field(default=30, ge=1, le=120)
    container: Literal["mp4", "webm"] = "mp4"
    seconds_per_image: float = Field(default=3.0, ge=0.5, le=30.0)


class SlideshowPreset:
    """Turn N still images into one video, each shown for `seconds_per_image`
    in input order — the counterpart to `concat` for stills rather than clips
    (topic-to-video workflow, `changes/2026-08-04-topic-to-image-workflow`).

    Each input is looped into a fixed-duration stream with `-loop 1 -t <secs>`
    *before* the filtergraph, then scaled/padded exactly like `concat` and
    concatenated video-only. `-t` takes the validated `seconds_per_image`
    float — never a raw string — so this is the same security shape as
    `ConcatPreset.compile`: bounded numeric knobs in, fixed argv out."""

    name: str = "slideshow"
    params_model: type[BaseModel] = SlideshowParams

    def compile(self, *, binary: str, inputs: Sequence[str], params: BaseModel) -> CompiledCommand:
        assert isinstance(params, SlideshowParams)  # validated by the runtime
        if len(inputs) < 1:
            raise CuratedCompileError("slideshow needs at least one input image")

        ext, vcodec, _acodec, mime = _CONTAINERS[params.container]
        w, h, fps, secs, n = (
            params.width,
            params.height,
            params.fps,
            params.seconds_per_image,
            len(inputs),
        )

        argv: list[str] = [binary, "-nostdin", "-y"]
        for path in inputs:
            argv += ["-loop", "1", "-t", str(secs), "-i", path]

        parts: list[str] = [
            f"[{i}:v]scale={w}:{h}:force_original_aspect_ratio=decrease,"
            f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps}[v{i}]"
            for i in range(n)
        ]
        chain = "".join(f"[v{i}]" for i in range(n))
        parts.append(f"{chain}concat=n={n}:v=1:a=0[outv]")

        out_rel = f"output.{ext}"
        argv += [
            "-filter_complex",
            ";".join(parts),
            "-map",
            "[outv]",
            "-c:v",
            vcodec,
            "-pix_fmt",
            "yuv420p",
            out_rel,
        ]

        return CompiledCommand(
            argv=argv,
            output=PresetOutput(attachment="media", rel_path=out_rel, mime=mime),
        )


class FfmpegBackend:
    """The `CuratedBackend` for ffmpeg. `id` matches `ToolSpec.entrypoint`."""

    id: str = "ffmpeg"  # plain attribute so it satisfies the `CuratedBackend` protocol

    def __init__(self, limits: MediaLimits | None = None) -> None:
        self.limits: MediaLimits = limits or media_limits()
        self.presets: Mapping[str, Preset] = {
            "concat": ConcatPreset(),
            "slideshow": SlideshowPreset(),
        }

    def resolve_binary(self) -> str:
        return _ffmpeg_binary()
