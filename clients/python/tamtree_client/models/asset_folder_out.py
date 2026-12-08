import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

T = TypeVar("T", bound="AssetFolderOut")


@_attrs_define
class AssetFolderOut:
    """
    Attributes:
        files (int):
        managed (bool):
        name (str):
        next_expiry (Union[None, datetime.datetime]):
        size_bytes (int):
        updated_at (datetime.datetime):
    """

    files: int
    managed: bool
    name: str
    next_expiry: Union[None, datetime.datetime]
    size_bytes: int
    updated_at: datetime.datetime
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        files = self.files

        managed = self.managed

        name = self.name

        next_expiry: Union[None, str]
        if isinstance(self.next_expiry, datetime.datetime):
            next_expiry = self.next_expiry.isoformat()
        else:
            next_expiry = self.next_expiry

        size_bytes = self.size_bytes

        updated_at = self.updated_at.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "files": files,
                "managed": managed,
                "name": name,
                "next_expiry": next_expiry,
                "size_bytes": size_bytes,
                "updated_at": updated_at,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        files = d.pop("files")

        managed = d.pop("managed")

        name = d.pop("name")

        def _parse_next_expiry(data: object) -> Union[None, datetime.datetime]:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                next_expiry_type_0 = isoparse(data)

                return next_expiry_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, datetime.datetime], data)

        next_expiry = _parse_next_expiry(d.pop("next_expiry"))

        size_bytes = d.pop("size_bytes")

        updated_at = isoparse(d.pop("updated_at"))

        asset_folder_out = cls(
            files=files,
            managed=managed,
            name=name,
            next_expiry=next_expiry,
            size_bytes=size_bytes,
            updated_at=updated_at,
        )

        asset_folder_out.additional_properties = d
        return asset_folder_out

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
