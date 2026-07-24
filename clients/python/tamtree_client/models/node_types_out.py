from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.node_type_out import NodeTypeOut


T = TypeVar("T", bound="NodeTypesOut")


@_attrs_define
class NodeTypesOut:
    """This instance's node registry as a compile/validate target (DP-B/B5):
    `api_version` is the resource envelope grammar it speaks, `items` the node
    types with the manifest version each is at. A flow pinned above a listed
    version (or naming a type not listed) will not run here.

        Attributes:
            api_version (str):
            items (list['NodeTypeOut']):
    """

    api_version: str
    items: list["NodeTypeOut"]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        api_version = self.api_version

        items = []
        for items_item_data in self.items:
            items_item = items_item_data.to_dict()
            items.append(items_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "api_version": api_version,
                "items": items,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.node_type_out import NodeTypeOut

        d = dict(src_dict)
        api_version = d.pop("api_version")

        items = []
        _items = d.pop("items")
        for items_item_data in _items:
            items_item = NodeTypeOut.from_dict(items_item_data)

            items.append(items_item)

        node_types_out = cls(
            api_version=api_version,
            items=items,
        )

        node_types_out.additional_properties = d
        return node_types_out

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
