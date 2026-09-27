"""In-process embeddings via fastembed — the code tier's worked reference (P11.3).

**Why this is a plugin and not a `ModelProfile`** (D-K5, D-G7). Every remote
embedding API is a declarative `ModelProfile`: a provider, a model name and an
endpoint, reachable through LiteLLM with no code at all. That is the primary
path and it covers almost everything. What it cannot express is a model with *no
endpoint* — an ONNX graph loaded into this process, embedding text on the worker's
own CPU. There is nothing for a route to point at, which is precisely the case
the code tier exists for, and this is the first thing to occupy it.

**No permissions at all**, and that is worth stating rather than assuming: the
model runs here, so there is no service to call, no credential to read and no
table to touch. A reviewer opening the first embedding plugin anyone reads should
be able to see that from `tamtree-plugin.toml` in one line.

**Installed as an extra**, not by default: `pip install tamtree-server[fastembed]`
pulls the runtime, and the first embed downloads the model. `register()` returns
quietly when `fastembed` is absent, so a default install boots with the
declarative tier alone and the inventory simply does not offer this — which is
what keeps a KB from naming a provider that cannot run.

**384 dimensions, as a `ClassVar`.** `BAAI/bge-small-en-v1.5` is small, fast on a
CPU and good enough that a local knowledge base is genuinely usable; 384 is also
inside pgvector's existing partial-HNSW width set (P6.3), so a knowledge base
indexed with it keeps its index rather than falling back to an exact scan. The
width being knowable *before* the first call is exactly why `EmbeddingProvider`
declares `dim` as a ClassVar.

**Blocking work goes to a thread.** `fastembed`'s `embed()` is synchronous and
CPU-bound; called directly it would stall the worker's event loop for the length
of a batch. `asyncio.to_thread` is what keeps an ingest from blocking every other
activity on the same worker.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, ClassVar

from tamtree_plugin_sdk import GROUP_EMBEDDING_PROVIDERS, ExtensionManifest
from tamtree_sdk import PluginRegistry

if TYPE_CHECKING:
    from fastembed import TextEmbedding

__all__ = ["FastEmbedProvider", "register"]

logger = logging.getLogger(__name__)

PLUGIN_NAME = "tamtree-embeddings-fastembed"

#: The declared cache setting's full key. Derived from the *distribution* name by
#: `plugin_settings_prefix`, which is why it carries `TAMTREE_` twice — a
#: non-namespaced key is refused at boot, so this is not a free choice.
CACHE_SETTING = "TAMTREE_PLUGIN_TAMTREE_EMBEDDINGS_FASTEMBED_CACHE"

#: Small, CPU-friendly, and 384-wide — inside pgvector's partial-HNSW width set,
#: so a KB indexed with it keeps its index (P6.3).
DEFAULT_MODEL = "BAAI/bge-small-en-v1.5"
DEFAULT_DIM = 384


def register(registry: PluginRegistry) -> None:
    """Register the provider, or return quietly.

    One reason not to register: `fastembed` is absent, which is the default
    install. An ImportError at boot would be a worse failure than an absent
    provider — and absence is already the honest signal, because the inventory is
    what the embedding picker renders from, so a provider that cannot run simply
    is not offered.

    Unlike the Qdrant plugin this does **not** require a host: there is no
    endpoint and no credential, so an ephemeral registry (`seed`, template
    validation, local `run`) can hold a working provider. The cache directory is
    read through the host when there is one and left to fastembed's own default
    when there is not.
    """
    try:  # optional extra — absent in the default install
        import fastembed  # noqa: F401
    except ImportError:
        return
    host = registry.host
    cache_dir = host.setting(CACHE_SETTING) if host is not None else None
    registry.register(
        GROUP_EMBEDDING_PROVIDERS,
        FastEmbedProvider.name,
        FastEmbedProvider(cache_dir=cache_dir or None),
        plugin=PLUGIN_NAME,
    )


class FastEmbedProvider:
    """`EmbeddingProvider` (D-G7) backed by a local ONNX model."""

    name: ClassVar[str] = "fastembed"
    dim: ClassVar[int] = DEFAULT_DIM
    #: §17.8: what the inventory and the embedding picker render. `group_label`
    #: is what puts it in the P5.1 dropdown with no frontend change, and the
    #: badge is what tells someone their text never leaves the machine — the one
    #: fact that would make anyone choose this over a remote API.
    manifest: ClassVar[ExtensionManifest] = ExtensionManifest(
        name="fastembed",
        display_name="On this machine (fastembed)",
        description=(
            "Runs a small embedding model inside Tamtree itself. No API key, no"
            " network, and nothing leaves this machine — slower on a large"
            " knowledge base than a hosted model, and free."
        ),
        tier="code",
        group_label="Built-in",
        badges=["in-process", "384 dimensions"],
    )

    def __init__(self, *, model: str = DEFAULT_MODEL, cache_dir: str | None = None) -> None:
        self._model_name = model
        self._cache_dir = cache_dir
        # Loaded on first use, not at boot: a worker that never ingests should
        # not pay for a model download, and `register()` runs on every process.
        self._model: TextEmbedding | None = None
        self._lock = asyncio.Lock()

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """One vector per input, in input order. Empty input returns empty."""
        if not texts:
            return []
        model = await self._ensure_model()
        # `fastembed.embed` is a synchronous generator over a CPU-bound ONNX
        # session; running it inline would stall the worker's event loop for the
        # length of the batch, and an ingest batch is not short.
        vectors = await asyncio.to_thread(
            lambda: [list(map(float, v)) for v in model.embed(list(texts))]
        )
        return vectors

    async def _ensure_model(self) -> Any:
        """Load the model once, under a lock.

        The lock matters: two activities embedding concurrently on one worker
        would otherwise both miss the cache and both start a download of the same
        model, which is slow in exactly the situation where slowness is noticed.
        """
        if self._model is not None:
            return self._model
        async with self._lock:
            if self._model is None:
                from fastembed import TextEmbedding

                logger.info("loading local embedding model %s", self._model_name)
                kwargs: dict[str, Any] = {"model_name": self._model_name}
                if self._cache_dir:
                    kwargs["cache_dir"] = self._cache_dir
                # A lambda rather than `to_thread(TextEmbedding, **kwargs)`:
                # `to_thread`'s own signature is `(func, *args, **kwargs)`, so a
                # splatted dict is checked against the *callable's* parameters
                # and mypy reads it as four wrong arguments.
                self._model = await asyncio.to_thread(lambda: TextEmbedding(**kwargs))
        return self._model
