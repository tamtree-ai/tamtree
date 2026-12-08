from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.flow_version_out import FlowVersionOut


T = TypeVar("T", bound="FlowVersionPage")


@_attrs_define
class FlowVersionPage:
    """
    Attributes:
        items (list['FlowVersionOut']):
        next_before (Union[None, Unset, int]):
        pinned (Union[Unset, list['FlowVersionOut']]):
    """

    items: list["FlowVersionOut"]
    next_before: Union[None, Unset, int] = UNSET
    pinned: Union[Unset, list["FlowVersionOut"]] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        items = []
        for items_item_data in self.items:
            items_item = items_item_data.to_dict()
            items.append(items_item)

        next_before: Union[None, Unset, int]
        if isinstance(self.next_before, Unset):
            next_before = UNSET
        else:
            next_before = self.next_before

        pinned: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.pinned, Unset):
            pinned = []
            for pinned_item_data in self.pinned:
                pinned_item = pinned_item_data.to_dict()
                pinned.append(pinned_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "items": items,
            }
        )
        if next_before is not UNSET:
            field_dict["next_before"] = next_before
        if pinned is not UNSET:
            field_dict["pinned"] = pinned

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.flow_version_out import FlowVersionOut

        d = dict(src_dict)
        items = []
        _items = d.pop("items")
        for items_item_data in _items:
            items_item = FlowVersionOut.from_dict(items_item_data)

            items.append(items_item)

        def _parse_next_before(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        next_before = _parse_next_before(d.pop("next_before", UNSET))

        pinned = []
        _pinned = d.pop("pinned", UNSET)
        for pinned_item_data in _pinned or []:
            pinned_item = FlowVersionOut.from_dict(pinned_item_data)

            pinned.append(pinned_item)

        flow_version_page = cls(
            items=items,
            next_before=next_before,
            pinned=pinned,
        )

        flow_version_page.additional_properties = d
        return flow_version_page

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
