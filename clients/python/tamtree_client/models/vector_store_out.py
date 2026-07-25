from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="VectorStoreOut")


@_attrs_define
class VectorStoreOut:
    """
    Attributes:
        name (str):
        native_hybrid (bool):
        native_keyword (bool):
    """

    name: str
    native_hybrid: bool
    native_keyword: bool
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        native_hybrid = self.native_hybrid

        native_keyword = self.native_keyword

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "name": name,
                "native_hybrid": native_hybrid,
                "native_keyword": native_keyword,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        name = d.pop("name")

        native_hybrid = d.pop("native_hybrid")

        native_keyword = d.pop("native_keyword")

        vector_store_out = cls(
            name=name,
            native_hybrid=native_hybrid,
            native_keyword=native_keyword,
        )

        vector_store_out.additional_properties = d
        return vector_store_out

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
