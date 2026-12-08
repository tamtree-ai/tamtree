import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

if TYPE_CHECKING:
    from ..models.memory_out_metadata import MemoryOutMetadata


T = TypeVar("T", bound="MemoryOut")


@_attrs_define
class MemoryOut:
    """
    Attributes:
        created_at (datetime.datetime):
        embed_profile (str):
        has_embedding (bool):
        id (str):
        metadata (MemoryOutMetadata):
        scope (str):
        scope_key (str):
        text (str):
        updated_at (datetime.datetime):
    """

    created_at: datetime.datetime
    embed_profile: str
    has_embedding: bool
    id: str
    metadata: "MemoryOutMetadata"
    scope: str
    scope_key: str
    text: str
    updated_at: datetime.datetime
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        created_at = self.created_at.isoformat()

        embed_profile = self.embed_profile

        has_embedding = self.has_embedding

        id = self.id

        metadata = self.metadata.to_dict()

        scope = self.scope

        scope_key = self.scope_key

        text = self.text

        updated_at = self.updated_at.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "created_at": created_at,
                "embed_profile": embed_profile,
                "has_embedding": has_embedding,
                "id": id,
                "metadata": metadata,
                "scope": scope,
                "scope_key": scope_key,
                "text": text,
                "updated_at": updated_at,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.memory_out_metadata import MemoryOutMetadata

        d = dict(src_dict)
        created_at = isoparse(d.pop("created_at"))

        embed_profile = d.pop("embed_profile")

        has_embedding = d.pop("has_embedding")

        id = d.pop("id")

        metadata = MemoryOutMetadata.from_dict(d.pop("metadata"))

        scope = d.pop("scope")

        scope_key = d.pop("scope_key")

        text = d.pop("text")

        updated_at = isoparse(d.pop("updated_at"))

        memory_out = cls(
            created_at=created_at,
            embed_profile=embed_profile,
            has_embedding=has_embedding,
            id=id,
            metadata=metadata,
            scope=scope,
            scope_key=scope_key,
            text=text,
            updated_at=updated_at,
        )

        memory_out.additional_properties = d
        return memory_out

    @property
    def additional_keys(self) -> list[str]:
        return list(self.additional_properties.keys())

    def __getitem__(self, key: str) -> Any:
        return self.additional_properties[key]

    def __setitem__(self, key: str, value: Any) -> None:
        self.additional_properties[key] = value

    def __delitem__(self, key: str) -> None:
        del self.additional_properties[key]

    def __contains__(self, key: str) -> bool:
        return key in self.additional_properties
