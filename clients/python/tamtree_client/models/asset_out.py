import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..models.asset_out_source import AssetOutSource

if TYPE_CHECKING:
    from ..models.asset_out_metadata import AssetOutMetadata


T = TypeVar("T", bound="AssetOut")


@_attrs_define
class AssetOut:
    """
    Attributes:
        content_hash (Union[None, str]):
        created_at (datetime.datetime):
        created_by_run_id (Union[None, str]):
        id (str):
        kind (str):
        metadata (AssetOutMetadata):
        mime_type (str):
        name (str):
        size_bytes (int):
        source (AssetOutSource):
        updated_at (datetime.datetime):
    """

    content_hash: Union[None, str]
    created_at: datetime.datetime
    created_by_run_id: Union[None, str]
    id: str
    kind: str
    metadata: "AssetOutMetadata"
    mime_type: str
    name: str
    size_bytes: int
    source: AssetOutSource
    updated_at: datetime.datetime
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        content_hash: Union[None, str]
        content_hash = self.content_hash

        created_at = self.created_at.isoformat()

        created_by_run_id: Union[None, str]
        created_by_run_id = self.created_by_run_id

        id = self.id

        kind = self.kind

        metadata = self.metadata.to_dict()

        mime_type = self.mime_type

        name = self.name

        size_bytes = self.size_bytes

        source = self.source.value

        updated_at = self.updated_at.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "content_hash": content_hash,
                "created_at": created_at,
                "created_by_run_id": created_by_run_id,
                "id": id,
                "kind": kind,
                "metadata": metadata,
                "mime_type": mime_type,
                "name": name,
                "size_bytes": size_bytes,
                "source": source,
                "updated_at": updated_at,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.asset_out_metadata import AssetOutMetadata

        d = dict(src_dict)

        def _parse_content_hash(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        content_hash = _parse_content_hash(d.pop("content_hash"))

        created_at = isoparse(d.pop("created_at"))

        def _parse_created_by_run_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        created_by_run_id = _parse_created_by_run_id(d.pop("created_by_run_id"))

        id = d.pop("id")

        kind = d.pop("kind")

        metadata = AssetOutMetadata.from_dict(d.pop("metadata"))

        mime_type = d.pop("mime_type")

        name = d.pop("name")

        size_bytes = d.pop("size_bytes")

        source = AssetOutSource(d.pop("source"))

        updated_at = isoparse(d.pop("updated_at"))

        asset_out = cls(
            content_hash=content_hash,
            created_at=created_at,
            created_by_run_id=created_by_run_id,
            id=id,
            kind=kind,
            metadata=metadata,
            mime_type=mime_type,
            name=name,
            size_bytes=size_bytes,
            source=source,
            updated_at=updated_at,
        )

        asset_out.additional_properties = d
        return asset_out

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
