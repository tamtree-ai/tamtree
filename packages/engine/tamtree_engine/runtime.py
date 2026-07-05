"""§6.5 `RuntimeContext` — dependency injection at the activity boundary.

Constructed once at worker boot and handed to class-based activities in
their constructor. Activities resolve every extension-family implementation
exclusively through `RuntimeContext.registry` (§20.2 rule 4: the kernel
never imports a concrete extension class — import-linter enforced).
"""

from dataclasses import dataclass

from pydantic import BaseModel
from tamtree_sdk import PluginRegistry

NAMESPACE_RUNS = "tamtree-runs"
NAMESPACE_SYSTEM = "tamtree-system"

TQ_DEFAULT = "tq-default"
TQ_HEAVY = "tq-heavy"
TQ_IO = "tq-io"
ALL_TASK_QUEUES = (TQ_DEFAULT, TQ_HEAVY, TQ_IO)


class EngineSettings(BaseModel):
    """Worker-boot configuration. Values come from the caller (the server's
    §18.1 `Settings` is the only module that reads the environment)."""

    temporal_address: str = "localhost:7233"
    namespace: str = NAMESPACE_RUNS
    task_queues: tuple[str, ...] = ALL_TASK_QUEUES
    ws_max_concurrent_heavy: int = 4  # MS4; enforced when heavy activities land (P4)


@dataclass(frozen=True)
class RuntimeContext:
    """Registry lookups + settings (+ object store client once refs-not-
    payloads lands at P1.5), shared by every activity on this worker."""

    registry: PluginRegistry
    settings: EngineSettings
    object_store: object | None = None
