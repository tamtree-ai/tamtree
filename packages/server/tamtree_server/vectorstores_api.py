"""P6.3 vector stores — list the registered `VectorStoreAdapter` backends (§17.5)
a KB may be stored in, with their capability flags. Feeds the KB create form's
storage picker; the set is dynamic (e.g. Qdrant only appears when configured), so
the frontend renders from this endpoint rather than hardcoding options.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from tamtree_server.auth import require_workspace
from tamtree_server.v1 import DepsDep

__all__ = ["vector_stores_router"]

vector_stores_router = APIRouter(prefix="/api", dependencies=[Depends(require_workspace)])


class VectorStoreOut(BaseModel):
    name: str
    native_hybrid: bool
    native_keyword: bool


class VectorStorePage(BaseModel):
    items: list[VectorStoreOut]


@vector_stores_router.get(
    "/vector-stores",
    deprecated=True,
    description=(
        "Deprecated — use `GET /api/extensions?family=vector_stores` (§17.8, G9), which "
        "returns the same stores plus their `ExtensionManifest`, tier and owning plugin, "
        "and works identically for every other extension family. Kept as a "
        "superset-compatible alias while the frontend migrates; the three fields below "
        "are unchanged."
    ),
)
async def list_vector_stores(deps: DepsDep) -> VectorStorePage:
    stores = deps.registry.vector_stores()
    items = [
        VectorStoreOut(
            name=name,
            native_hybrid=adapter.capabilities.native_hybrid,
            native_keyword=adapter.capabilities.native_keyword,
        )
        for name, adapter in sorted(stores.items())
    ]
    return VectorStorePage(items=items)
