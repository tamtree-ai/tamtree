"""§17.1 Items — the unit of data flowing between nodes."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class BinaryRef(BaseModel):
    """Reference to binary payload in the object store — never inline bytes."""

    id: str  # uuid
    file_name: str | None = None
    mime_type: str
    size_bytes: int
    storage_key: str  # "ws/{workspace_id}/binary/{id}"


class Item(BaseModel):
    """One unit of data on a port; `json` carries structured data, `binary` named attachments."""

    model_config = ConfigDict(populate_by_name=True)

    json_: dict[str, Any] = Field(default_factory=dict, alias="json")
    binary: dict[str, BinaryRef] | None = None
