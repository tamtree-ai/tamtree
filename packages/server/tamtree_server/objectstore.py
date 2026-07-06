"""§18.1 object-store composition: `TAMTREE_OBJECT_STORE` → an engine
`ObjectStore`. Dev/single-node is `file://<path>` (relative paths resolve
against the working directory); the S3-compatible backend lands with WS8 and
will slot in here without touching any caller.
"""

from pathlib import Path

from tamtree_engine import FileObjectStore, ObjectStore

__all__ = ["build_object_store"]


def build_object_store(url: str) -> ObjectStore:
    if url.startswith("file://"):
        return FileObjectStore(Path(url.removeprefix("file://")))
    raise ValueError(f"unsupported object store URL {url!r} (only file:// until WS8)")
