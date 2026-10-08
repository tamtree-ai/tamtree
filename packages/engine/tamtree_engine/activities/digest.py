"""Digest activities (D2 to D6): what `DigestWorkflow` and `DigestSweepWorkflow`
do outside workflow code. Every read and write is through the `DigestStore`
seam; the workflow only ever sees counts, times and the runs to start."""

import contextlib
from datetime import UTC, datetime, timedelta

from tamtree_kernel.ids import uuid7
from temporalio import activity

from tamtree_engine.activities.boundary import run_error_boundary, worker_misconfigured
from tamtree_engine.digest import DigestRunSpec, DigestSignaller, release_payload
from tamtree_engine.models import (
    DigestKey,
    DigestRelease,
    DigestReleaseInput,
    DigestStatus,
    DigestSweepInput,
    DigestSweepResult,
)
from tamtree_engine.polling import PER_ITEM_RUN_CAP
from tamtree_engine.runtime import RuntimeContext
from tamtree_engine.stores import DigestStore, ObjectStore, trigger_input_key

__all__ = ["RELEASE_RETRY_S", "DigestActivities"]

# How long a release waits after admission refused it (budget, quota, an
# inactive flow) before asking again. The rows stay waiting meanwhile.
RELEASE_RETRY_S = 60.0


class DigestActivities:
    """Class-based activities receiving the boot-time RuntimeContext (§6.5).
    `signaller` is the runs-namespace `signal_with_start` the sweep uses; None
    on a worker that cannot reach Temporal, where the sweep only prunes."""

    def __init__(self, ctx: RuntimeContext, *, signaller: DigestSignaller | None = None) -> None:
        self._ctx = ctx
        self._signaller = signaller

    def _digests(self) -> DigestStore:
        if self._ctx.digests is None:
            raise worker_misconfigured("a digest store")
        return self._ctx.digests

    def _store(self) -> ObjectStore:
        if self._ctx.object_store is None:
            raise worker_misconfigured("an object store")
        return self._ctx.object_store

    @activity.defn
    @run_error_boundary
    async def digest_status(self, key: DigestKey) -> DigestStatus:
        """The key's waiting items and the active trigger's settings, read at
        the top of every loop so a republish changes the rule (R4)."""
        return await self._digests().status(key)

    @activity.defn
    @run_error_boundary
    async def release_digest(self, inp: DigestReleaseInput) -> DigestRelease:
        """Claim up to `max_items` waiting rows, oldest first, and create the
        run(s) that carry them — in one transaction (D3). Admission refused ⇒
        nothing claimed and `retry_after_s` set. A replayed release (the
        activity crashed after commit) hands its committed runs back."""
        digests = self._digests()
        key = inp.key
        # The workflow *run* id, not just the workflow id: a key's workflow ends
        # when nothing waits and the next add starts a new run under the same
        # id, whose release 0 must not "recover" the previous run's release 0.
        # An activity retry keeps the run id, which is what recovery needs.
        info = activity.info()
        idem_prefix = f"digest:{info.workflow_id}:{info.workflow_run_id}:{inp.release_seq}:"
        recovered = await digests.release_runs(key.workspace_id, idempotency_prefix=idem_prefix)
        if recovered:
            status = await digests.status(key)
            return DigestRelease(
                runs=recovered,
                flow_id=status.settings.flow_id if status.settings else None,
                more_waiting=status.count > 0,
            )
        status = await digests.status(key)
        settings = status.settings
        if settings is None:
            return DigestRelease()  # deactivated meanwhile: the rows wait (D7)
        # One more than the cap tells "exactly full" from "more are waiting".
        entries = await digests.pending(key, limit=settings.max_items + 1)
        truncated = len(entries) > settings.max_items
        entries = entries[: settings.max_items]
        if not entries:
            return DigestRelease(flow_id=settings.flow_id)
        if settings.fire_mode == "per_key_item":
            if len(entries) > PER_ITEM_RUN_CAP:
                # One run per item, but never more runs per release than a poll
                # fire may start; the rest go in the next release, at once.
                entries, truncated = entries[:PER_ITEM_RUN_CAP], True
            batches = [[entry] for entry in entries]
        else:
            batches = [entries]
        key_text = entries[0].key
        specs: list[DigestRunSpec] = []
        for index, batch in enumerate(batches):
            run_id = str(uuid7())
            input_ref = trigger_input_key(key.workspace_id, run_id)
            # Written before the admission transaction, like a poll fire's
            # items: a crash here leaves a harmless orphan object.
            await self._store().put_json(
                input_ref,
                {
                    "main": [
                        {
                            "json": release_payload(key_text, batch, truncated=truncated),
                            "binary": None,
                        }
                    ]
                },
            )
            specs.append(
                DigestRunSpec(
                    run_id=run_id,
                    idempotency_key=f"{idem_prefix}{index}",
                    input_ref=input_ref,
                    item_ids=tuple(entry.id for entry in batch),
                )
            )
        created = await digests.create_release_runs(key, settings, specs=specs)
        if created is None:
            for spec in specs:
                with contextlib.suppress(Exception):
                    await self._store().delete_prefix(spec.input_ref)
            return DigestRelease(flow_id=settings.flow_id, retry_after_s=RELEASE_RETRY_S)
        return DigestRelease(runs=created, flow_id=settings.flow_id, more_waiting=truncated)

    @activity.defn
    @run_error_boundary
    async def sweep_digests(self, inp: DigestSweepInput) -> DigestSweepResult:
        """Hourly (tamtree-system): re-signal keys whose signal was lost (D6)
        and delete released rows past retention. A worker booted without the
        digest seam has nothing to sweep and reports zero."""
        digests = self._ctx.digests
        if digests is None:
            return DigestSweepResult()
        resignalled = 0
        if self._signaller is not None:
            now = datetime.now(UTC)
            for key in await digests.stranded(
                grace_s=inp.grace_s, limit_per_workspace=inp.max_per_workspace
            ):
                try:
                    await self._signaller(key, now)
                except Exception as error:  # one key never fails the sweep
                    activity.logger.warning("digest sweep: could not signal a key: %s", error)
                    continue
                resignalled += 1
        deleted = await digests.prune_released(
            before=datetime.now(UTC) - timedelta(days=inp.retention_days),
            limit_per_workspace=inp.max_per_workspace,
        )
        return DigestSweepResult(resignalled=resignalled, deleted=deleted)
