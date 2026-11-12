"""`FakePipelineContext` — a `PipelineContext` with no platform behind it (2.14.0).

For testing ingest and query stages: it records what a stage reported, warned
and ledgered, and answers `complete()` from a script (or echoes the prompt), so
an LLM-backed enricher is testable without a model.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from tamtree_plugin_sdk.host import HostServices, UsageEntry

__all__ = ["FakePipelineContext"]


class FakePipelineContext:
    def __init__(
        self,
        *,
        workspace_id: str = "ws_test",
        kb_id: str = "kb_test",
        host: HostServices | None = None,
        completion: str | Callable[[str], str] | None = None,
    ) -> None:
        self.workspace_id = workspace_id
        self.kb_id = kb_id
        self._host = host
        self._completion = completion
        self.stages: list[str] = []
        self.warnings: list[str] = []
        self.ledgered: list[UsageEntry] = []
        self.prompts: list[dict[str, Any]] = []

    @property
    def host(self) -> HostServices | None:
        return self._host

    async def report_stage(self, stage: str) -> None:
        self.stages.append(stage)

    def warn(self, message: str) -> None:
        self.warnings.append(message)

    async def ledger(self, entry: UsageEntry) -> None:
        self.ledgered.append(entry)

    async def complete(self, prompt: str, *, profile: str = "", system: str = "") -> str:
        self.prompts.append({"prompt": prompt, "profile": profile, "system": system})
        if callable(self._completion):
            return self._completion(prompt)
        if self._completion is not None:
            return self._completion
        return f"[completion] {prompt[:80]}"
