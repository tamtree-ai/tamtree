from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="NodeTypeDetailOut")


@_attrs_define
class NodeTypeDetailOut:
    """One node type's full manifest: params schema, ports, the credential it
    takes, and whether it touches the outside world (`side_effecting`).

        Attributes:
            category (str):
            description (str):
            display_name (str):
            kind (str):
            type_ (str):
            version (int):
    """

    category: str
    description: str
    display_name: str
    kind: str
    type_: str
    version: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        category = self.category

        description = self.description

        display_name = self.display_name

        kind = self.kind

        type_ = self.type_

        version = self.version

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "category": category,
                "description": description,
                "display_name": display_name,
                "kind": kind,
                "type": type_,
                "version": version,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        category = d.pop("category")

        description = d.pop("description")

        display_name = d.pop("display_name")

        kind = d.pop("kind")

        type_ = d.pop("type")

        version = d.pop("version")

        node_type_detail_out = cls(
            category=category,
            description=description,
            display_name=display_name,
            kind=kind,
            type_=type_,
            version=version,
        )

        node_type_detail_out.additional_properties = d
        return node_type_detail_out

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
