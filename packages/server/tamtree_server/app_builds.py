"""Pipeline B's control plane (D16 batch 6) — published App versions become
images.

`apps.py` inserts a version and returns; this is what makes that insert a
promise. Every tick claims the versions still waiting for an image, fetches the
tree the publish route stored, hands it to the runtime repository's builder, and
writes down what came back through the **column-scoped** grant the engine role
holds: `status`, `status_reason`, `image_digest`, `sbom_uri`, `scan_status`,
`built_at`. The manifest, the content hash and the entrypoints are not in that
grant and are not this module's business — the answer to "that published version
is wrong" is always a new version.

**Two kinds of failure, and they are not written the same way.**

* A *tenant* fault — packages that will not install, a tree that will not build,
  an image the scanner refuses — moves the version to `failed` with a sentence
  the publisher can act on. It is terminal, because trying it again produces the
  same message and an alert nobody reads.
* An *operations* fault — no object store on this worker, no base image
  configured, a BuildKit that is down — leaves the version exactly where it is.
  A publisher must not have to republish because our cluster was having a bad
  afternoon, and `pending` is not a broken state: nothing dispatches to a
  version that is not `ready`, so waiting is the safe direction.

**What is refused rather than guessed at.** A version whose `context_uri` is
null names bytes nobody stored. Substituting an empty tree would produce an
image that builds, pushes, scans clean and executes nothing, so the builder is
never asked: the version fails with the reason. That refusal is the reason the
column is nullable at all.
"""

from __future__ import annotations

import asyncio
import json
import logging
import shlex
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol, runtime_checkable

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine
from tamtree_engine.models import AppBuildResult, AppBuildTarget
from tamtree_engine.stores import ObjectStore

from tamtree_server.apps import (
    STATUS_BUILDING,
    STATUS_FAILED,
    STATUS_PENDING,
    STATUS_READY,
)
from tamtree_server.settings import Settings

__all__ = [
    "AppBuildOutcome",
    "AppBuildPlan",
    "AppImageBuilder",
    "PgAppBuildReconciler",
    "SubprocessAppImageBuilder",
    "build_app_build_reconciler",
    "sbom_key",
]

logger = logging.getLogger(__name__)

#: How long a `building` row may sit untouched before the sweep assumes the
#: worker holding it is gone. Generously past the build timeout: reclaiming a
#: build that is still running would push the same image twice, and the cost of
#: waiting is one extra tick.
_STALE_BUILD = timedelta(minutes=45)


def sbom_key(workspace_id: str, app_id: str, content_hash: str) -> str:
    """Where this image's SBOM lives — beside the build context it came from,
    under the same `ws/` fence, keyed by the same content hash. REM-9's licence
    inventory is a per-*bytes* fact, so two versions of identical bytes share
    one document rather than accumulating twins."""
    return f"ws/{workspace_id}/apps/{app_id}/{content_hash}.spdx.json"


@dataclass(frozen=True)
class AppBuildPlan:
    """One version, as the builder needs it. The wire form of this is the JSON
    object `build_app.py` reads on stdin — see `docs/app-pipeline.md` in the
    runtime repo — so the field names here are a contract, not a convenience."""

    workspace_id: str
    app_id: str
    app_slug: str
    version_id: str
    version: int
    language: str
    content_hash: str
    #: Where the published tree is. `None` is what this module refuses.
    context_uri: str | None
    entrypoints: Sequence[str]
    packages: Sequence[dict[str, Any]]
    manifest: dict[str, Any]


@dataclass(frozen=True)
class AppBuildOutcome:
    """What the builder came back with. `ok` is the whole verdict; everything
    else is what gets written to the row."""

    ok: bool
    image_digest: str | None = None
    scan_status: str | None = None
    sbom: bytes | None = None
    reason: str | None = None


@runtime_checkable
class AppImageBuilder(Protocol):
    """The seam across the repository line.

    Takes a plan and the published bytes, returns an outcome. It is handed the
    *bytes* rather than an object-store key on purpose: the store is the control
    plane's, the credentials for it are the control plane's, and a builder that
    could fetch from it would be a second component with a reason to hold them.
    """

    async def build(self, plan: AppBuildPlan, context: bytes) -> AppBuildOutcome: ...


class SubprocessAppImageBuilder:
    """`deploy/build/build_app.py` from the runtime repository, as a subprocess.

    The same shape `HelmRuntimeProvisioner` uses for `helm`, and for the same
    reason: the thing that knows how to build an App image ships with the
    runtime, not with the product, and shelling it keeps that true without
    either repository importing the other. The plan goes in on stdin, one JSON
    object comes back on stdout, and a failed build is a *result* — the row has
    to be written either way.
    """

    def __init__(
        self,
        builder_bin: str,
        *,
        buildkit_addr: str,
        registry: str,
        base_image: str,
        insecure_registry: bool = False,
        timeout_s: float = 900.0,
        python_bin: str = "python3",
    ) -> None:
        self._builder_bin = builder_bin
        self._buildkit_addr = buildkit_addr
        self._registry = registry
        self._base_image = base_image
        self._insecure_registry = insecure_registry
        self._timeout_s = timeout_s
        self._python_bin = python_bin

    async def build(self, plan: AppBuildPlan, context: bytes) -> AppBuildOutcome:
        import tempfile
        from pathlib import Path

        payload = {
            "workspace_id": plan.workspace_id,
            "app_id": plan.app_id,
            "app_slug": plan.app_slug,
            "version": plan.version,
            "language": plan.language,
            "content_hash": plan.content_hash,
            "base_image": self._base_image,
            "registry": self._registry,
            "entrypoints": list(plan.entrypoints),
            "packages": list(plan.packages),
            "manifest": plan.manifest,
        }
        with tempfile.TemporaryDirectory(prefix="tamtree-app-build-") as tmp:
            # The context is written to a file rather than piped: it is a tar
            # the builder has to seek in, and stdin is already carrying the plan.
            context_path = Path(tmp) / "context.tar.gz"
            context_path.write_bytes(context)
            sbom_path = Path(tmp) / "sbom.spdx.json"
            argv = [
                self._python_bin,
                self._builder_bin,
                "--context",
                str(context_path),
                "--sbom-out",
                str(sbom_path),
                "--buildkit-addr",
                self._buildkit_addr,
                "--timeout-s",
                str(int(self._timeout_s)),
            ]
            if self._insecure_registry:
                argv.append("--insecure-registry")
            logger.info("app build: %s", shlex.join(argv))
            try:
                process = await asyncio.create_subprocess_exec(
                    *argv,
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(json.dumps(payload).encode()),
                    timeout=self._timeout_s,
                )
            except (TimeoutError, OSError) as error:
                # The builder itself failing to run is *ours*, not the App's —
                # reported as an outcome with no reason the publisher would be
                # asked to act on, so the caller can tell the two apart.
                logger.warning("app build could not be started: %s", error)
                return AppBuildOutcome(ok=False, reason=None)
            if stderr:
                logger.info("app build output:\n%s", stderr.decode(errors="replace")[-4000:])
            try:
                result = json.loads(stdout.decode() or "{}")
            except ValueError:
                logger.warning("app build produced no readable result")
                return AppBuildOutcome(ok=False, reason=None)
            sbom = sbom_path.read_bytes() if sbom_path.exists() else None
        return AppBuildOutcome(
            ok=bool(result.get("ok")),
            image_digest=result.get("image_digest"),
            scan_status=result.get("scan_status"),
            sbom=sbom,
            reason=result.get("reason"),
        )


class PgAppBuildReconciler:
    """Postgres-backed `AppBuilder`: the queue, the claim, and the write-back.

    Nothing here decides what an image contains. It decides *which* version is
    next, whether it can be built at all, and what the row says afterwards.
    """

    def __init__(
        self,
        engine: AsyncEngine,
        *,
        settings: Settings,
        builder: AppImageBuilder | None,
        object_store: ObjectStore | None,
    ) -> None:
        self._engine = engine
        self._settings = settings
        self._builder = builder
        self._object_store = object_store

    # --- the queue ---------------------------------------------------------

    async def scan(self, *, limit: int) -> list[AppBuildTarget]:
        """Versions waiting for an image, oldest publish first.

        `app_versions` carries FORCE RLS, so this is a per-workspace read in one
        transaction — the same shape the runtime sweep uses, and it lands on the
        partial index the migration created for exactly this query (`status <>
        'ready'`), so an established workspace's thousand ready versions cost
        nothing to skip.

        Two kinds of row come back: `pending` (never built) and `building` rows
        that have sat untouched past `_STALE_BUILD`, which is a worker that died
        holding one. `failed` is terminal and is not swept — the publisher's next
        publish is what retries it.
        """
        stale_before = datetime.now(UTC) - _STALE_BUILD
        actionable: list[tuple[datetime, AppBuildTarget]] = []
        async with self._engine.begin() as conn:
            for workspace_id in await self._workspaces(conn):
                await conn.execute(
                    text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
                )
                rows = (
                    await conn.execute(
                        text(
                            "SELECT id, created_at FROM app_versions"
                            " WHERE status = :pending"
                            "    OR (status = :building AND updated_at < :stale)"
                            " ORDER BY created_at"
                            " LIMIT :limit"
                        ),
                        {
                            "pending": STATUS_PENDING,
                            "building": STATUS_BUILDING,
                            "stale": stale_before,
                            "limit": limit,
                        },
                    )
                ).all()
                for row in rows:
                    actionable.append(
                        (
                            row.created_at,
                            AppBuildTarget(workspace_id=workspace_id, version_id=str(row.id)),
                        )
                    )
        # First-come across the fleet, not per workspace: a tenant who published
        # twenty Apps a minute ago waits behind the version published before
        # them, and a capped tick cannot starve a quiet workspace.
        actionable.sort(key=lambda item: item[0])
        return [target for _, target in actionable[:limit]]

    async def _workspaces(self, conn: AsyncConnection) -> list[str]:
        """Every workspace id. `workspaces` is the tenant root and carries no
        RLS — the policy column *is* its id."""
        rows = (await conn.execute(text("SELECT id FROM workspaces"))).all()
        return [str(row.id) for row in rows]

    # --- one version -------------------------------------------------------

    async def build(self, workspace_id: str, version_id: str) -> AppBuildResult:
        """Claim, build, write back — and never inside one transaction.

        A build takes minutes; holding a workspace-scoped transaction open
        across it would idle a connection per build and make the claim useless
        anyway, since nothing else could read the row to see it was taken.
        """
        plan = await self._plan(workspace_id, version_id)
        if plan is None:
            # Deleted between the scan and now (REM-7, or an App removed) —
            # nothing to do, and not an error.
            return AppBuildResult(version_id=version_id, status="absent")

        refusal = await self._refusal(workspace_id, plan)
        if refusal is not None:
            reason, terminal = refusal
            if not terminal:
                # Ours, not theirs. The row stays where it is and the next tick
                # tries again.
                logger.warning("app build deferred for version %s: %s", version_id, reason)
                return AppBuildResult(version_id=version_id, status=STATUS_PENDING, reason=reason)
            await self._write(workspace_id, version_id, status=STATUS_FAILED, reason=reason)
            return AppBuildResult(version_id=version_id, status=STATUS_FAILED, reason=reason)

        if not await self._claim(workspace_id, version_id):
            # Another worker took it between the scan and the claim. Its status
            # is whatever that worker has made of it — reported, not fought over.
            current = await self._status(workspace_id, version_id)
            return AppBuildResult(version_id=version_id, status=current or "absent")

        assert self._builder is not None and self._object_store is not None
        assert plan.context_uri is not None
        context = await self._object_store.get_bytes(plan.context_uri)
        if context is None:
            # The row names a key the store does not have. That is not a
            # deployment fault — those bytes were this version's identity, and
            # no later attempt will find them.
            reason = "this version's files are no longer in storage"
            await self._write(workspace_id, version_id, status=STATUS_FAILED, reason=reason)
            return AppBuildResult(version_id=version_id, status=STATUS_FAILED, reason=reason)

        outcome = await self._builder.build(plan, context)
        if not outcome.ok:
            if outcome.reason is None:
                # The builder could not run at all — ours. Put the version back
                # in the queue rather than failing a publish for it.
                await self._write(workspace_id, version_id, status=STATUS_PENDING, reason=None)
                return AppBuildResult(
                    version_id=version_id,
                    status=STATUS_PENDING,
                    reason="the builder could not be reached",
                )
            await self._write(
                workspace_id,
                version_id,
                status=STATUS_FAILED,
                reason=outcome.reason,
                scan_status=outcome.scan_status,
                image_digest=outcome.image_digest,
            )
            return AppBuildResult(
                version_id=version_id, status=STATUS_FAILED, reason=outcome.reason
            )

        sbom_uri = await self._store_sbom(plan, outcome.sbom)
        await self._write(
            workspace_id,
            version_id,
            status=STATUS_READY,
            reason=None,
            image_digest=outcome.image_digest,
            scan_status=outcome.scan_status,
            sbom_uri=sbom_uri,
            built=True,
        )
        return AppBuildResult(
            version_id=version_id, status=STATUS_READY, image_digest=outcome.image_digest
        )

    # --- the decision before the build -------------------------------------

    async def _refusal(self, workspace_id: str, plan: AppBuildPlan) -> tuple[str, bool] | None:
        """Why this version cannot be built now, and whether that is terminal.

        `(reason, True)` fails the version — the publisher has to act.
        `(reason, False)` leaves it queued — we have to act.
        """
        if self._builder is None or self._object_store is None:
            return ("this deployment has no App builder configured", False)
        base = (self._settings.app_build_base_image or "").strip()
        if not base:
            return ("no runtime image is configured to build App images on", False)
        fleet_digest = (self._settings.app_runtime_image_digest or "").strip()
        if fleet_digest and not base.endswith(fleet_digest):
            # An App built on one agent and served by a pod running another is a
            # skew nothing downstream would notice — the image would start, the
            # gRPC handshake would pass, and only the App's behaviour would be
            # wrong. Two settings hold one fact; this is what keeps them honest.
            return ("the App build base image is not the digest this fleet runs", False)
        if plan.context_uri is None:
            # The publish that created this row had no object store. Refused
            # rather than guessed at: an empty tree would build and run nothing.
            return ("this version's files were not stored, so it cannot be built", True)
        packages = await self._package_state(workspace_id, plan.version_id)
        if packages == "resolving":
            # Not a failure and not ours either — the resolver is mid-flight.
            # The next tick asks again; publish-then-build is meant to overlap.
            return ("waiting for this App's packages to finish resolving", False)
        if packages == "failed":
            return ("this App's packages could not be resolved — check the versions", True)
        return None

    async def _package_state(self, workspace_id: str, version_id: str) -> str | None:
        async with self._scoped(workspace_id) as conn:
            row = (
                await conn.execute(
                    text(
                        "SELECT s.status FROM app_versions v"
                        " JOIN code_package_sets s ON s.id = v.package_set_id"
                        " WHERE v.id = CAST(:id AS uuid)"
                    ),
                    {"id": version_id},
                )
            ).first()
        return None if row is None else str(row.status)

    # --- persistence -------------------------------------------------------

    async def _plan(self, workspace_id: str, version_id: str) -> AppBuildPlan | None:
        async with self._scoped(workspace_id) as conn:
            row = (
                (
                    await conn.execute(
                        text(
                            "SELECT v.id, v.app_id, v.version, v.content_hash, v.context_uri,"
                            "       v.manifest, v.entrypoints, v.status,"
                            "       a.slug, a.language,"
                            "       s.resolved"
                            "  FROM app_versions v"
                            "  JOIN apps a ON a.id = v.app_id"
                            "  LEFT JOIN code_package_sets s ON s.id = v.package_set_id"
                            " WHERE v.id = CAST(:id AS uuid)"
                        ),
                        {"id": version_id},
                    )
                )
                .mappings()
                .first()
            )
        if row is None:
            return None
        return AppBuildPlan(
            workspace_id=workspace_id,
            app_id=str(row["app_id"]),
            app_slug=str(row["slug"]),
            version_id=str(row["id"]),
            version=int(row["version"]),
            language=str(row["language"]),
            content_hash=str(row["content_hash"]),
            context_uri=row["context_uri"],
            entrypoints=list(row["entrypoints"]),
            packages=list(row["resolved"] or []),
            manifest=dict(row["manifest"] or {}),
        )

    async def _claim(self, workspace_id: str, version_id: str) -> bool:
        """`pending → building`, conditionally. The `WHERE` is the whole of the
        mutual exclusion: two workers scanning the same tick both try, and
        Postgres decides which one is building this version."""
        stale_before = datetime.now(UTC) - _STALE_BUILD
        async with self._scoped(workspace_id) as conn:
            row = (
                await conn.execute(
                    text(
                        "UPDATE app_versions"
                        "   SET status = :building, status_reason = NULL, updated_at = now()"
                        " WHERE id = CAST(:id AS uuid)"
                        "   AND (status = :pending"
                        "        OR (status = :building AND updated_at < :stale))"
                        " RETURNING id"
                    ),
                    {
                        "id": version_id,
                        "building": STATUS_BUILDING,
                        "pending": STATUS_PENDING,
                        "stale": stale_before,
                    },
                )
            ).first()
        return row is not None

    async def _status(self, workspace_id: str, version_id: str) -> str | None:
        async with self._scoped(workspace_id) as conn:
            row = (
                await conn.execute(
                    text("SELECT status FROM app_versions WHERE id = CAST(:id AS uuid)"),
                    {"id": version_id},
                )
            ).first()
        return None if row is None else str(row.status)

    async def _write(
        self,
        workspace_id: str,
        version_id: str,
        *,
        status: str,
        reason: str | None,
        image_digest: str | None = None,
        scan_status: str | None = None,
        sbom_uri: str | None = None,
        built: bool = False,
    ) -> None:
        """Every column in this statement is in the engine role's grant, and
        none outside it is. A future convenience that wanted to "just fix" a
        manifest here would get a permission denied, which is the correct
        outcome — the answer is a new version."""
        async with self._scoped(workspace_id) as conn:
            await conn.execute(
                text(
                    "UPDATE app_versions"
                    "   SET status = :status,"
                    "       status_reason = :reason,"
                    "       image_digest = COALESCE(:image_digest, image_digest),"
                    "       scan_status = COALESCE(:scan_status, scan_status),"
                    "       sbom_uri = COALESCE(:sbom_uri, sbom_uri),"
                    "       built_at = CASE WHEN :built THEN now() ELSE built_at END,"
                    "       updated_at = now()"
                    " WHERE id = CAST(:id AS uuid)"
                ),
                {
                    "id": version_id,
                    "status": status,
                    "reason": reason[:500] if reason else None,
                    "image_digest": image_digest,
                    "scan_status": scan_status,
                    "sbom_uri": sbom_uri,
                    "built": built,
                },
            )

    async def _store_sbom(self, plan: AppBuildPlan, sbom: bytes | None) -> str | None:
        if not sbom or self._object_store is None:
            return None
        key = sbom_key(plan.workspace_id, plan.app_id, plan.content_hash)
        try:
            await self._object_store.put_bytes(key, sbom)
        except Exception:
            # A build that produced an image and could not file its SBOM is
            # still a build that produced an image. Losing the inventory is
            # worth a log; failing the version over it would take a working App
            # away for a storage hiccup.
            logger.warning("could not store the SBOM for app version %s", plan.version_id)
            return None
        return key

    def _scoped(self, workspace_id: str) -> Any:
        from contextlib import asynccontextmanager

        @asynccontextmanager
        async def _ctx() -> Any:
            async with self._engine.begin() as conn:
                await conn.execute(
                    text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
                )
                yield conn

        return _ctx()


def build_app_build_reconciler(
    engine: AsyncEngine, *, settings: Settings, object_store: ObjectStore | None
) -> PgAppBuildReconciler:
    """Worker boot's one call.

    The builder is present only when one is configured — a path to the runtime
    repository's `build_app.py`, a BuildKit address and a registry. Its absence
    is a real deployment (self-host without a build cluster, a dev box, the CLI
    runner), and it is expressed as a missing component rather than a flag
    inside one, so an absent builder cannot be called by mistake.
    """
    builder: AppImageBuilder | None = None
    builder_bin = (settings.app_build_builder_bin or "").strip()
    addr = (settings.app_build_buildkit_addr or "").strip()
    registry = (settings.app_build_registry or "").strip()
    if builder_bin and addr and registry:
        builder = SubprocessAppImageBuilder(
            builder_bin,
            buildkit_addr=addr,
            registry=registry,
            base_image=settings.app_build_base_image,
            insecure_registry=settings.app_build_insecure_registry,
            timeout_s=float(settings.app_build_timeout_s),
        )
    return PgAppBuildReconciler(
        engine, settings=settings, builder=builder, object_store=object_store
    )
