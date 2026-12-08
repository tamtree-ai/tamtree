import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

if TYPE_CHECKING:
    from ..models.asset_meta_out_metadata import AssetMetaOutMetadata


T = TypeVar("T", bound="AssetMetaOut")


@_attrs_define
class AssetMetaOut:
    """An asset's metadata — never its bytes (fetch those with
    `GET /v1/assets/{id}/content` where a run reaches it).

        Attributes:
            created_at (datetime.datetime):
            created_by_run_id (Union[None, str]):
            id (str):
            kind (str):
            metadata (AssetMetaOutMetadata):
            mime_type (str):
            name (str):
            size_bytes (int):
    """

    created_at: datetime.datetime
    created_by_run_id: Union[None, str]
    id: str
    kind: str
    metadata: "AssetMetaOutMetadata"
    mime_type: str
    name: str
    size_bytes: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        created_at = self.created_at.isoformat()

        created_by_run_id: Union[None, str]
        created_by_run_id = self.created_by_run_id

        id = self.id

        kind = self.kind

        metadata = self.metadata.to_dict()

        mime_type = self.mime_type

        name = self.name

        size_bytes = self.size_bytes

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "created_at": created_at,
                "created_by_run_id": created_by_run_id,
                "id": id,
                "kind": kind,
                "metadata": metadata,
                "mime_type": mime_type,
                "name": name,
                "size_bytes": size_bytes,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.asset_meta_out_metadata import AssetMetaOutMetadata

        d = dict(src_dict)
        created_at = isoparse(d.pop("created_at"))

        def _parse_created_by_run_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        created_by_run_id = _parse_created_by_run_id(d.pop("created_by_run_id"))

        id = d.pop("id")

        kind = d.pop("kind")

        metadata = AssetMetaOutMetadata.from_dict(d.pop("metadata"))

        mime_type = d.pop("mime_type")

        name = d.pop("name")

        size_bytes = d.pop("size_bytes")

        asset_meta_out = cls(
            created_at=created_at,
            created_by_run_id=created_by_run_id,
            id=id,
            kind=kind,
            metadata=metadata,
            mime_type=mime_type,
            name=name,
            size_bytes=size_bytes,
        )

        asset_meta_out.additional_properties = d
        return asset_meta_out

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
