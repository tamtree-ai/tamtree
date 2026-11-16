import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..models.asset_out_source import AssetOutSource
from ..types import UNSET, Unset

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
        deleted_at (Union[None, Unset, datetime.datetime]):
        deletes_at (Union[None, Unset, datetime.datetime]):
        expires_at (Union[None, Unset, datetime.datetime]):
        folder (Union[None, Unset, str]):
        last_used_at (Union[None, Unset, datetime.datetime]):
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
    deleted_at: Union[None, Unset, datetime.datetime] = UNSET
    deletes_at: Union[None, Unset, datetime.datetime] = UNSET
    expires_at: Union[None, Unset, datetime.datetime] = UNSET
    folder: Union[None, Unset, str] = UNSET
    last_used_at: Union[None, Unset, datetime.datetime] = UNSET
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

        deleted_at: Union[None, Unset, str]
        if isinstance(self.deleted_at, Unset):
            deleted_at = UNSET
        elif isinstance(self.deleted_at, datetime.datetime):
            deleted_at = self.deleted_at.isoformat()
        else:
            deleted_at = self.deleted_at

        deletes_at: Union[None, Unset, str]
        if isinstance(self.deletes_at, Unset):
            deletes_at = UNSET
        elif isinstance(self.deletes_at, datetime.datetime):
            deletes_at = self.deletes_at.isoformat()
        else:
            deletes_at = self.deletes_at

        expires_at: Union[None, Unset, str]
        if isinstance(self.expires_at, Unset):
            expires_at = UNSET
        elif isinstance(self.expires_at, datetime.datetime):
            expires_at = self.expires_at.isoformat()
        else:
            expires_at = self.expires_at

        folder: Union[None, Unset, str]
        if isinstance(self.folder, Unset):
            folder = UNSET
        else:
            folder = self.folder

        last_used_at: Union[None, Unset, str]
        if isinstance(self.last_used_at, Unset):
            last_used_at = UNSET
        elif isinstance(self.last_used_at, datetime.datetime):
            last_used_at = self.last_used_at.isoformat()
        else:
            last_used_at = self.last_used_at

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
        if deleted_at is not UNSET:
            field_dict["deleted_at"] = deleted_at
        if deletes_at is not UNSET:
            field_dict["deletes_at"] = deletes_at
        if expires_at is not UNSET:
            field_dict["expires_at"] = expires_at
        if folder is not UNSET:
            field_dict["folder"] = folder
        if last_used_at is not UNSET:
            field_dict["last_used_at"] = last_used_at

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

        def _parse_deleted_at(data: object) -> Union[None, Unset, datetime.datetime]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                deleted_at_type_0 = isoparse(data)

                return deleted_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, datetime.datetime], data)

        deleted_at = _parse_deleted_at(d.pop("deleted_at", UNSET))

        def _parse_deletes_at(data: object) -> Union[None, Unset, datetime.datetime]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                deletes_at_type_0 = isoparse(data)

                return deletes_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, datetime.datetime], data)

        deletes_at = _parse_deletes_at(d.pop("deletes_at", UNSET))

        def _parse_expires_at(data: object) -> Union[None, Unset, datetime.datetime]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                expires_at_type_0 = isoparse(data)

                return expires_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, datetime.datetime], data)

        expires_at = _parse_expires_at(d.pop("expires_at", UNSET))

        def _parse_folder(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        folder = _parse_folder(d.pop("folder", UNSET))

        def _parse_last_used_at(data: object) -> Union[None, Unset, datetime.datetime]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                last_used_at_type_0 = isoparse(data)

                return last_used_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, datetime.datetime], data)

        last_used_at = _parse_last_used_at(d.pop("last_used_at", UNSET))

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
            deleted_at=deleted_at,
            deletes_at=deletes_at,
            expires_at=expires_at,
            folder=folder,
            last_used_at=last_used_at,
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
