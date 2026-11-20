"""Contract-test bases for the application's own Protocols (§17 intro, D17).

`WorkspaceResolver`, `AuthProvider`, `EntitlementGate`, `AuditSink`,
`AuthorizationPolicy`,
`IdempotencyStore` and `AssetStore` are implemented by the application, not by
plugins (S7, C3), so their conformance suites are kernel. The plugin-family
bases are in `tamtree_plugin_sdk.testing.contracts`; subclass either the same
way — override the `make_*` factory and name the subclass `Test...`.
"""

from tamtree_plugin_sdk.assets import AssetInfo, AssetStore

from tamtree_kernel.extensions import IdempotencyStore
from tamtree_kernel.hooks import (
    AuditEntry,
    AuditSink,
    AuthorizationPolicy,
    AuthProvider,
    EntitlementGate,
    Grants,
    PromotionApprover,
    PromotionReview,
    WorkspaceContext,
    WorkspaceResolver,
    WorkspaceSpanRouter,
)


class IdempotencyStoreContract:
    def make_store(self) -> IdempotencyStore:
        raise NotImplementedError("override make_store()")

    async def test_missing_key_returns_none(self) -> None:
        store = self.make_store()
        assert isinstance(store, IdempotencyStore)
        assert await store.get("ws_a:absent") is None

    async def test_put_then_get(self) -> None:
        store = self.make_store()
        await store.put("ws_a:run1:t1", {"status": "sent"}, 3600)
        assert await store.get("ws_a:run1:t1") == {"status": "sent"}


class WorkspaceResolverContract:
    def make_resolver(self) -> WorkspaceResolver:
        raise NotImplementedError("override make_resolver()")

    def make_request(self) -> object:
        from fastapi import Request

        scope = {
            "type": "http",
            "method": "GET",
            "path": "/",
            "headers": [],
            "query_string": b"",
        }
        return Request(scope)

    async def test_resolve_returns_workspace_context(self) -> None:
        from fastapi import Request

        resolver = self.make_resolver()
        assert isinstance(resolver, WorkspaceResolver)
        request = self.make_request()
        assert isinstance(request, Request)
        context = await resolver.resolve(request)
        assert isinstance(context, WorkspaceContext)


class AuthProviderContract:
    def make_provider(self) -> AuthProvider:
        raise NotImplementedError("override make_provider()")

    def make_request(self) -> object:
        from fastapi import Request

        scope = {
            "type": "http",
            "method": "GET",
            "path": "/",
            "headers": [],
            "query_string": b"",
        }
        return Request(scope)

    def test_routers_is_list(self) -> None:
        provider = self.make_provider()
        assert isinstance(provider, AuthProvider)
        assert isinstance(provider.routers(), list)

    async def test_authenticate_returns_context_or_none(self) -> None:
        from fastapi import Request

        provider = self.make_provider()
        request = self.make_request()
        assert isinstance(request, Request)
        context = await provider.authenticate(request)
        assert context is None or isinstance(context, WorkspaceContext)


class EntitlementGateContract:
    def make_gate(self) -> EntitlementGate:
        raise NotImplementedError("override make_gate()")

    async def test_check_returns_bool(self) -> None:
        gate = self.make_gate()
        assert isinstance(gate, EntitlementGate)
        assert isinstance(await gate.check("ws_a", "widgets"), bool)


class AuditSinkContract:
    def make_sink(self) -> AuditSink:
        raise NotImplementedError("override make_sink()")

    async def test_record_accepts_entry(self) -> None:
        sink = self.make_sink()
        assert isinstance(sink, AuditSink)
        await sink.record(AuditEntry(action="flow.publish", workspace_id="ws_a"))


class AuthorizationPolicyContract:
    def make_policy(self) -> AuthorizationPolicy:
        raise NotImplementedError("override make_policy()")

    async def test_grants_returns_grants(self) -> None:
        policy = self.make_policy()
        assert isinstance(policy, AuthorizationPolicy)
        assert isinstance(policy.resource_scoped, bool)
        grants = await policy.grants("ws_a", "user_a", "viewer")
        assert isinstance(grants, Grants)

    async def test_a_missing_role_is_not_an_error(self) -> None:
        grants = await self.make_policy().grants("ws_a", "user_a", None)
        assert isinstance(grants, Grants)


class PromotionApproverContract:
    """§17.7 `PromotionApprover` conformance: answers a gate-passing candidate
    with a bool (licensing S6)."""

    def make_approver(self) -> PromotionApprover:
        raise NotImplementedError("override make_approver()")

    async def test_answers_a_gate_passing_candidate(self) -> None:
        approver = self.make_approver()
        assert isinstance(approver, PromotionApprover)
        verdict = await approver.review(
            PromotionReview(
                workspace_id="ws_a",
                flow_id="f1",
                version_id="v2",
                candidate_version=2,
                eval_score=0.9,
            )
        )
        assert verdict in (True, False)


class WorkspaceSpanRouterContract:
    """§17.7 `WorkspaceSpanRouter` conformance: processors as a list, content
    as a bool, both answered synchronously (S10)."""

    def make_router(self) -> WorkspaceSpanRouter:
        raise NotImplementedError("override make_router()")

    def test_span_processors_is_a_list(self) -> None:
        router = self.make_router()
        assert isinstance(router, WorkspaceSpanRouter)
        assert isinstance(router.span_processors(), list)

    def test_wants_content_answers_a_bool(self) -> None:
        assert self.make_router().wants_content("ws_a") in (True, False)


class AssetStoreContract:
    """§17.3 `AssetStore` conformance: immutable save with content-hash dedupe,
    resolve by id/name, and filtered listing (all tenant-scoped)."""

    def make_store(self) -> AssetStore:
        raise NotImplementedError("override make_store()")

    async def test_save_then_resolve_by_id_and_name(self) -> None:
        store = self.make_store()
        assert isinstance(store, AssetStore)
        info = await store.save(
            data=b"logo-bytes", name="logo", mime_type="image/png", metadata={"tags": ["brand"]}
        )
        assert isinstance(info, AssetInfo)
        assert info.kind == "image"  # auto-detected from the MIME type
        assert info.source == "generated"  # a save from a run is generated
        assert info.content_storage_key == f"{info.storage_key}/content"
        assert (await store.resolve(asset_id=info.id)) == info
        assert (await store.resolve(name="logo")) == info

    async def test_save_dedupes_identical_bytes(self) -> None:
        store = self.make_store()
        first = await store.save(data=b"same", name="a", mime_type="text/plain")
        again = await store.save(data=b"same", name="b", mime_type="text/plain")
        assert again.id == first.id  # content-hash dedupe returns the existing asset

    async def test_dedupe_merges_tags_and_flags_deduped(self) -> None:
        store = self.make_store()
        first = await store.save(
            data=b"same", name="a", mime_type="text/plain", metadata={"tags": ["draft"]}
        )
        assert first.deduped is False  # a fresh save is never a dedupe hit
        again = await store.save(
            data=b"same", name="b", mime_type="text/plain", metadata={"tags": ["approved"]}
        )
        assert again.id == first.id
        assert again.deduped is True  # dedupe hit is flagged
        assert set(again.metadata.get("tags", [])) == {"draft", "approved"}  # tags merged in
        # The merged tag is findable via List-by-tag (the bug R7 fixes).
        assert [a.id for a in await store.list(tags=["approved"])] == [first.id]

    async def test_resolve_missing_returns_none(self) -> None:
        store = self.make_store()
        assert await store.resolve(asset_id="nope") is None
        assert await store.resolve(name="nope") is None
        assert await store.resolve() is None

    async def test_list_filters_by_kind_and_tags(self) -> None:
        store = self.make_store()
        await store.save(
            data=b"img", name="pic", mime_type="image/png", metadata={"tags": ["promo"]}
        )
        await store.save(data=b"doc", name="notes", mime_type="text/plain")
        images = await store.list(kind="image")
        assert [a.name for a in images] == ["pic"]
        promo = await store.list(tags=["promo"])
        assert [a.name for a in promo] == ["pic"]
        by_name = await store.list(name_query="not")
        assert [a.name for a in by_name] == ["notes"]
        assert await store.list(kind="video") == []

    async def test_list_honors_the_created_date_window(self) -> None:
        """F4: `created_after`/`created_before` bound the listing (a fake that
        ignored them silently returned everything)."""
        from datetime import UTC, datetime, timedelta

        store = self.make_store()
        await store.save(data=b"img", name="pic", mime_type="image/png")
        now = datetime.now(UTC)
        future, past = now + timedelta(days=1), now - timedelta(days=1)
        assert [a.name for a in await store.list(created_before=future)] == ["pic"]
        assert await store.list(created_after=future) == []  # nothing after tomorrow
        assert await store.list(created_before=past) == []  # nothing before yesterday
