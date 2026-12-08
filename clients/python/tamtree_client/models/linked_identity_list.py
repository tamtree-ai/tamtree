from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.linked_identity_out import LinkedIdentityOut


T = TypeVar("T", bound="LinkedIdentityList")


@_attrs_define
class LinkedIdentityList:
    """
    Attributes:
        has_password (bool):
        items (list['LinkedIdentityOut']):
    """

    has_password: bool
    items: list["LinkedIdentityOut"]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        has_password = self.has_password

        items = []
        for items_item_data in self.items:
            items_item = items_item_data.to_dict()
            items.append(items_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "has_password": has_password,
                "items": items,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.linked_identity_out import LinkedIdentityOut

        d = dict(src_dict)
        has_password = d.pop("has_password")

        items = []
        _items = d.pop("items")
        for items_item_data in _items:
            items_item = LinkedIdentityOut.from_dict(items_item_data)

            items.append(items_item)

        linked_identity_list = cls(
            has_password=has_password,
            items=items,
        )

        linked_identity_list.additional_properties = d
        return linked_identity_list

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
