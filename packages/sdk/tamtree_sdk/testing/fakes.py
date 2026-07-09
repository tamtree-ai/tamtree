"""Fakes for contract tests. Full ``NodeTestKit`` is in ``node_test_kit`` (P5.4)."""

import logging
from typing import Any

import httpx

from tamtree_sdk.events import RunEvent
from tamtree_sdk.items import BinaryRef, Item


class FakeExecutionContext:
    """In-memory `ExecutionContext` (§17.3) for exercising nodes in tests."""

    def __init__(
        self,
        *,
        run_id: str = "run_test",
        node_id: str = "node_test",
        workspace_id: str = "ws_test",
        inputs: dict[str, list[Item]] | None = None,
        params: dict[str, Any] | None = None,
        credentials: dict[str, dict[str, str]] | None = None,
        model_profiles: dict[str, dict[str, Any]] | None = None,
        routing_rules: dict[str, list[str]] | None = None,
        egress_block_private: bool = False,
        egress_allowlist: list[str] | None = None,
    ) -> None:
        self.run_id = run_id
        self.node_id = node_id
        self.workspace_id = workspace_id
        self.logger = logging.getLogger("tamtree.testing")
        self.events: list[RunEvent] = []
        self.usage: list[dict[str, Any]] = []
        self._inputs = inputs if inputs is not None else {"main": []}
        self._params = params or {}
        self._credentials = credentials or {}
        self._model_profiles = model_profiles or {}
        self._routing_rules = routing_rules or {}  # P6.6: tier -> ordered profile names
        self._binaries: dict[str, bytes] = {}
        self._http: httpx.AsyncClient | None = None
        self._egress_block_private = egress_block_private
        self._egress_allowlist = list(egress_allowlist or [])

    def input_items(self, port: str = "main") -> list[Item]:
        return list(self._inputs.get(port, []))

    def param(self, name: str, item: Item | None = None) -> Any:
        return self._params.get(name)

    async def credential(self, type_: str) -> dict[str, str]:
        return dict(self._credentials[type_])

    def http(self) -> httpx.AsyncClient:
        if self._http is None:
            self._http = httpx.AsyncClient()
        return self._http

    async def validate_egress(self, host: str, port: int = 0) -> None:
        from tamtree_sdk.http_client import check_egress_host

        await check_egress_host(
            host,
            port or 443,
            block_private=self._egress_block_private,
            egress_allowlist=self._egress_allowlist,
        )

    async def put_binary(
        self, data: bytes, mime_type: str, file_name: str | None = None
    ) -> BinaryRef:
        binary_id = f"bin_{len(self._binaries)}"
        ref = BinaryRef(
            id=binary_id,
            file_name=file_name,
            mime_type=mime_type,
            size_bytes=len(data),
            storage_key=f"ws/{self.workspace_id}/binary/{binary_id}",
        )
        self._binaries[ref.storage_key] = data
        return ref

    async def get_binary(self, ref: BinaryRef) -> bytes:
        return self._binaries[ref.storage_key]

    async def emit_event(self, event: RunEvent) -> None:
        self.events.append(event)

    def report_usage(
        self, *, tokens_in: int, tokens_out: int, provider: str = "", model: str = ""
    ) -> None:
        self.usage.append(
            {
                "tokens_in": tokens_in,
                "tokens_out": tokens_out,
                "provider": provider,
                "model": model,
            }
        )

    async def model_profile(self, name: str | None = None) -> dict[str, Any]:
        if name is not None:
            profile = self._model_profiles.get(name)
            if profile is None:
                raise KeyError(f"no model profile named {name!r}")
            return dict(profile)
        for profile in self._model_profiles.values():
            if profile.get("is_default"):
                return dict(profile)
        raise KeyError("no default model profile configured")

    async def model_route(
        self, *, tier: str | None = None, name: str | None = None
    ) -> list[dict[str, Any]]:
        """P6.6: pin (`name`) → tier route (`routing_rules`) → workspace
        default. Names that do not resolve are skipped, mirroring the real
        resolver; an empty result raises, like `model_profile`."""
        if name is not None:
            return [await self.model_profile(name)]
        if tier is not None and tier in self._routing_rules:
            route: list[dict[str, Any]] = []
            for profile_name in self._routing_rules[tier]:
                profile = self._model_profiles.get(profile_name)
                if profile is not None:
                    route.append(dict(profile))
            if route:
                return route
        return [await self.model_profile(None)]


class FakeIngestContext:
    """In-memory `IngestContext` (§17.8) for exercising knowledge sources."""

    def __init__(self, *, workspace_id: str = "ws_test", kb_id: str = "kb_test") -> None:
        self.workspace_id = workspace_id
        self.kb_id = kb_id
        self.objects: dict[str, bytes] = {}

    async def put_object(self, data: bytes, mime_type: str) -> str:
        content_ref = f"ws/{self.workspace_id}/kb/{self.kb_id}/obj_{len(self.objects)}"
        self.objects[content_ref] = data
        return content_ref
