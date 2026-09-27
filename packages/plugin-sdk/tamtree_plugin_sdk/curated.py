"""The curated-tool contract (§17.6, D11) — what a curated backend *is*, with
none of the machinery that runs one.

A curated tool is one whose implementation is a **fixed, non-arbitrary binary
invocation**: ffmpeg today, a Remotion render or a thumbnailer tomorrow. The
value of the family is that adding one is a *registration*, never a new runtime
— isolation, gating, materialization and limits are written once, server-side,
in `CuratedCliToolRuntime`.

Two units carry all the per-tool variation, and both live here rather than
beside that runtime, because they are the half an **out-of-tree author** has to
be able to name:

- `CuratedBackend` — everything that varies per tool: how to find its binary,
  its curated operation vocabulary (`presets`), and its resource `limits`.
- `Preset` — one curated operation, and the security boundary: a pydantic
  `params_model` that validates every knob to a bounded numeric/enum value
  *before* any argv exists, and a pure `compile` returning a **fixed argv list**
  — never a shell string, never a user-interpolated filtergraph.

Why the split is drawn exactly here: the runtime imports the SEC-D1 sandbox and
the hosted-profile gate, neither of which a plugin may reach or should carry. A
backend, by contract, does no I/O beyond resolving its own binary path — so it
is pure enough to live in the SDK, and a plugin registering one through the
`tamtree.curated_backends` entry-point group never touches sandbox internals.
That is what makes "registered into a shared registry" true rather than
aspirational: the host composes the runtime, the plugin contributes a backend.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from pydantic import BaseModel

__all__ = [
    "CompiledCommand",
    "CuratedBackend",
    "CuratedCompileError",
    "MediaLimits",
    "Preset",
    "PresetOutput",
]


@dataclass(frozen=True)
class MediaLimits:
    """Per-backend resource ceilings for a curated render (decision E: media
    limits are the tool's own, independent of the code node's config). A node
    may request a *lower* timeout, never a higher one — a platform ceiling must
    not be undercut.

    Two of the three fields are not what their names suggest on Linux, and a
    backend that sizes them by the obvious reading gets them wrong:

    - **`timeout_s` is spent as CPU-seconds, not wall-seconds.** It becomes
      `RLIMIT_CPU`, which is a *cross-core* budget: a render using four cores
      burns four CPU-seconds per wall-second. A tree that renders in 5s wall can
      easily spend 8 to 9 CPU-seconds, and a backend budgeting wall-time will kill
      its own renders on a busy worker.
    - **`memory_mb` becomes `RLIMIT_AS`, which caps *virtual* address space**,
      not resident memory — and `limit_address_space` exists because for some
      runtimes that distinction is fatal rather than conservative."""

    fsize_bytes: int
    timeout_s: int
    memory_mb: int
    #: Whether `memory_mb` is enforced as an `RLIMIT_AS` ceiling. Default on,
    #: which is right for every tool that allocates roughly what it uses.
    #:
    #: A browser-based renderer is the case it is wrong for: Chrome and V8
    #: reserve an enormous virtual region at startup (measured ~6 TB of VmSize
    #: against ~890 MB of RSS), so *any* `RLIMIT_AS` a worker could survive
    #: kills the child during Node's own startup, before the tool's code runs at
    #: all. Turning it off is not a request for more memory — the limit was
    #: never measuring memory for such a tool.
    #:
    #: **A backend that sets this to False owes a replacement ceiling and must
    #: say what it is** (a runtime flag, a cgroup, or an explicitly documented
    #: none). It is declared per backend rather than inferred so that switching
    #: off a resource control is a visible line in a reviewable file.
    limit_address_space: bool = True


@dataclass(frozen=True)
class PresetOutput:
    """Where a preset writes its single output inside the sandbox workdir, and
    how the result should surface. `rel_path` stays at the workdir root so the
    sandbox never has to create a nested output directory."""

    attachment: str  # attachment name the ref is returned under
    rel_path: str  # e.g. "output.mp4" — workdir-relative, no subdirectory
    mime: str


@dataclass(frozen=True)
class CompiledCommand:
    """A preset's fixed plan: the exact argv to exec and the file to collect."""

    argv: list[str]
    output: PresetOutput


class CuratedCompileError(Exception):
    """A preset cannot build a command for the given (already type-valid) params
    — e.g. too few inputs for the operation. A node error, never a silent skip."""


@runtime_checkable
class Preset(Protocol):
    """One curated operation. `params_model` is the security boundary: it
    validates every knob to a bounded numeric/enum value, so `compile` only ever
    sees typed values and can build a fixed argv with no user string in it."""

    name: str
    params_model: type[BaseModel]

    def compile(self, *, binary: str, inputs: Sequence[str], params: BaseModel) -> CompiledCommand:
        """Return the fixed argv + output plan. `inputs` are workdir-relative
        paths of the materialized input files, in order. Pure — no I/O."""
        ...


@runtime_checkable
class CuratedBackend(Protocol):
    """Everything that varies per curated tool, and nothing else.

    `resolve_binary` is the one method permitted to touch the filesystem, and
    only to find an executable. It raises when the binary is absent on this
    worker — in-tree backends raise `tamtree_nodes.runtime_base.MissingRuntime`;
    a plugin backend may raise any exception, which the runtime reports as the
    tool being unavailable rather than as a render failure."""

    id: str  # matches `ToolSpec.entrypoint`, e.g. "ffmpeg"
    limits: MediaLimits
    presets: Mapping[str, Preset]

    def resolve_binary(self) -> str:
        """The tool's executable path, or raise if it is not installed here."""
        ...
