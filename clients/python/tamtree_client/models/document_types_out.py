from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.document_type_out import DocumentTypeOut


T = TypeVar("T", bound="DocumentTypesOut")


@_attrs_define
class DocumentTypesOut:
    """What an upload may be (knowledge indexing 1.6). Studio's dropzone reads
    this rather than keeping its own list, so the two cannot drift.

        Attributes:
            max_bytes (int):
            types (list['DocumentTypeOut']):
    """

    max_bytes: int
    types: list["DocumentTypeOut"]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        max_bytes = self.max_bytes

        types = []
        for types_item_data in self.types:
            types_item = types_item_data.to_dict()
            types.append(types_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "max_bytes": max_bytes,
                "types": types,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.document_type_out import DocumentTypeOut

        d = dict(src_dict)
        max_bytes = d.pop("max_bytes")

        types = []
        _types = d.pop("types")
        for types_item_data in _types:
            types_item = DocumentTypeOut.from_dict(types_item_data)

            types.append(types_item)

        document_types_out = cls(
            max_bytes=max_bytes,
            types=types,
        )

        document_types_out.additional_properties = d
        return document_types_out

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
