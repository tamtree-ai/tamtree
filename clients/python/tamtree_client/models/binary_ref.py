from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="BinaryRef")


@_attrs_define
class BinaryRef:
    """Reference to binary payload in the object store — never inline bytes.

    Attributes:
        id (str):
        mime_type (str):
        size_bytes (int):
        storage_key (str):
        file_name (Union[None, Unset, str]):
    """

    id: str
    mime_type: str
    size_bytes: int
    storage_key: str
    file_name: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        mime_type = self.mime_type

        size_bytes = self.size_bytes

        storage_key = self.storage_key

        file_name: Union[None, Unset, str]
        if isinstance(self.file_name, Unset):
            file_name = UNSET
        else:
            file_name = self.file_name

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "mime_type": mime_type,
                "size_bytes": size_bytes,
                "storage_key": storage_key,
            }
        )
        if file_name is not UNSET:
            field_dict["file_name"] = file_name

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        id = d.pop("id")

        mime_type = d.pop("mime_type")

        size_bytes = d.pop("size_bytes")

        storage_key = d.pop("storage_key")

        def _parse_file_name(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        file_name = _parse_file_name(d.pop("file_name", UNSET))

        binary_ref = cls(
            id=id,
            mime_type=mime_type,
            size_bytes=size_bytes,
            storage_key=storage_key,
            file_name=file_name,
        )

        binary_ref.additional_properties = d
        return binary_ref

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
