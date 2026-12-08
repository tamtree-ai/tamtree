from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.workspace_membership_out import WorkspaceMembershipOut


T = TypeVar("T", bound="WorkspaceMembershipList")


@_attrs_define
class WorkspaceMembershipList:
    """
    Attributes:
        current_workspace_id (str):
        items (list['WorkspaceMembershipOut']):
    """

    current_workspace_id: str
    items: list["WorkspaceMembershipOut"]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        current_workspace_id = self.current_workspace_id

        items = []
        for items_item_data in self.items:
            items_item = items_item_data.to_dict()
            items.append(items_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "current_workspace_id": current_workspace_id,
                "items": items,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.workspace_membership_out import WorkspaceMembershipOut

        d = dict(src_dict)
        current_workspace_id = d.pop("current_workspace_id")

        items = []
        _items = d.pop("items")
        for items_item_data in _items:
            items_item = WorkspaceMembershipOut.from_dict(items_item_data)

            items.append(items_item)

        workspace_membership_list = cls(
            current_workspace_id=current_workspace_id,
            items=items,
        )

        workspace_membership_list.additional_properties = d
        return workspace_membership_list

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
