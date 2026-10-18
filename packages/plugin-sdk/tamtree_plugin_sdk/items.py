"""§17.1 Items — the unit of data flowing between nodes."""

import hashlib
import hmac
import json
import os
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import VERSION as PYDANTIC_VERSION
from pydantic import BaseModel, ConfigDict, Field


class UrlSource(BaseModel):
    """Where an external file can be fetched: a link, often signed and short-lived."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: Literal["url"]
    url: str
    expires_at: datetime | None = None


class S3Source(BaseModel):
    """Where an external file lives: an object in the customer's S3, read with
    `credential_id`, a connection of the same workspace.

    `credential_type` and `region` may be left out by code that knows only the
    connection's id (a step param picks it): the reader then takes the kind
    from the connection's fields and the region from its default."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: Literal["s3"]
    bucket: str
    key: str
    region: str | None = None
    version_id: str | None = None
    credential_id: str
    credential_type: Literal["aws_s3", "aws_role"] | None = None


ExternalSource = Annotated[UrlSource | S3Source, Field(discriminator="kind")]


def _none_unless_set() -> Any:
    """A `None`-default field that is left out when `None` (`exclude_if`), for
    a field added in 2.6.0: a ref without a source serializes exactly as
    before, with no `source: null` in every stored output, pinned item and
    event. Runtime only, so the JSON schema is unchanged. `exclude_if` arrived
    in pydantic 2.12; an older one serializes the nulls."""
    major, minor = (int(part) for part in PYDANTIC_VERSION.split(".")[:2])
    if (major, minor) >= (2, 12):
        return Field(default=None, exclude_if=lambda value: value is None)
    return Field(default=None)


class BinaryRef(BaseModel):
    """Reference to binary payload in the object store — never inline bytes.

    With `source` set the bytes start outside Tamtree (ADR 0010): `storage_key`
    is then where they are stored *if* a step reads them, in the run's scratch
    prefix, and `get_binary` fetches them from `source` the first time. Only
    platform code that makes such a ref signs it (`source_sig`); a `source`
    without a valid signature is never read, so an item a Code node or a
    webhook shaped cannot make Tamtree fetch on its behalf."""

    id: str  # uuid
    file_name: str | None = None
    mime_type: str
    size_bytes: int
    storage_key: str  # "ws/{workspace_id}/binary/{id}"
    source: ExternalSource | None = _none_unless_set()
    source_sig: str | None = _none_unless_set()


#: The server key that signs external sources. Unset, no source is signed and
#: none is read: the feature fails closed.
BINARY_SOURCE_KEY_ENV = "TAMTREE_BINARY_SOURCE_KEY"


def binary_source_key() -> bytes | None:
    """`TAMTREE_BINARY_SOURCE_KEY` as bytes, or None when unset. Read per call
    and in one place, so the code that signs a source (a node) and the code
    that checks it (the engine) cannot disagree on the key."""
    raw = os.environ.get(BINARY_SOURCE_KEY_ENV, "").strip()
    return raw.encode() if raw else None


def canonical_source(source: UrlSource | S3Source) -> bytes:
    """The bytes a source signature covers: its fields as sorted, compact JSON.
    Every field is included, so changing any of them — the key, the region, a
    link's expiry — invalidates the signature."""
    return json.dumps(
        source.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
    ).encode()


def source_signature(
    *, key: bytes, workspace_id: str, ref_id: str, source: UrlSource | S3Source
) -> str:
    """HMAC-SHA256 over (workspace, ref id, source), hex. Binding the workspace
    and the ref id stops a signed source being replayed into another workspace
    or onto another ref."""
    message = b"\n".join((b"tamtree-binary-source-v1", workspace_id.encode(), ref_id.encode()))
    return hmac.new(key, message + b"\n" + canonical_source(source), hashlib.sha256).hexdigest()


def source_signature_valid(*, key: bytes, workspace_id: str, ref: BinaryRef) -> bool:
    """Whether `ref.source_sig` is this workspace's signature over `ref.source`.
    False for a ref with no source or no signature, and in constant time."""
    if ref.source is None or not ref.source_sig:
        return False
    expected = source_signature(
        key=key, workspace_id=workspace_id, ref_id=ref.id, source=ref.source
    )
    return hmac.compare_digest(expected, ref.source_sig)


class Item(BaseModel):
    """One unit of data on a port; `json` carries structured data, `binary` named attachments."""

    model_config = ConfigDict(populate_by_name=True)

    json_: dict[str, Any] = Field(default_factory=dict, alias="json")
    binary: dict[str, BinaryRef] | None = None
