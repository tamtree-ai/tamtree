from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.flow_rollup_entry import FlowRollupEntry
    from ..models.flow_rollup_totals import FlowRollupTotals


T = TypeVar("T", bound="FlowRollup")


@_attrs_define
class FlowRollup:
    """
    Attributes:
        items (list['FlowRollupEntry']):
        totals (FlowRollupTotals):
        window_days (int):
    """

    items: list["FlowRollupEntry"]
    totals: "FlowRollupTotals"
    window_days: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        items = []
        for items_item_data in self.items:
            items_item = items_item_data.to_dict()
            items.append(items_item)

        totals = self.totals.to_dict()

        window_days = self.window_days

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "items": items,
                "totals": totals,
                "window_days": window_days,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.flow_rollup_entry import FlowRollupEntry
        from ..models.flow_rollup_totals import FlowRollupTotals

        d = dict(src_dict)
        items = []
        _items = d.pop("items")
        for items_item_data in _items:
            items_item = FlowRollupEntry.from_dict(items_item_data)

            items.append(items_item)

        totals = FlowRollupTotals.from_dict(d.pop("totals"))

        window_days = d.pop("window_days")

        flow_rollup = cls(
            items=items,
            totals=totals,
            window_days=window_days,
        )

        flow_rollup.additional_properties = d
        return flow_rollup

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
