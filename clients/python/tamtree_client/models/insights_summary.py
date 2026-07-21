from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.daily_point import DailyPoint
    from ..models.quality_row import QualityRow
    from ..models.top_flow import TopFlow
    from ..models.totals import Totals


T = TypeVar("T", bound="InsightsSummary")


@_attrs_define
class InsightsSummary:
    """
    Attributes:
        daily (list['DailyPoint']):
        quality (list['QualityRow']):
        range_days (int):
        top_flows (list['TopFlow']):
        totals (Totals):
    """

    daily: list["DailyPoint"]
    quality: list["QualityRow"]
    range_days: int
    top_flows: list["TopFlow"]
    totals: "Totals"
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        daily = []
        for daily_item_data in self.daily:
            daily_item = daily_item_data.to_dict()
            daily.append(daily_item)

        quality = []
        for quality_item_data in self.quality:
            quality_item = quality_item_data.to_dict()
            quality.append(quality_item)

        range_days = self.range_days

        top_flows = []
        for top_flows_item_data in self.top_flows:
            top_flows_item = top_flows_item_data.to_dict()
            top_flows.append(top_flows_item)

        totals = self.totals.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "daily": daily,
                "quality": quality,
                "range_days": range_days,
                "top_flows": top_flows,
                "totals": totals,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.daily_point import DailyPoint
        from ..models.quality_row import QualityRow
        from ..models.top_flow import TopFlow
        from ..models.totals import Totals

        d = dict(src_dict)
        daily = []
        _daily = d.pop("daily")
        for daily_item_data in _daily:
            daily_item = DailyPoint.from_dict(daily_item_data)

            daily.append(daily_item)

        quality = []
        _quality = d.pop("quality")
        for quality_item_data in _quality:
            quality_item = QualityRow.from_dict(quality_item_data)

            quality.append(quality_item)

        range_days = d.pop("range_days")

        top_flows = []
        _top_flows = d.pop("top_flows")
        for top_flows_item_data in _top_flows:
            top_flows_item = TopFlow.from_dict(top_flows_item_data)

            top_flows.append(top_flows_item)

        totals = Totals.from_dict(d.pop("totals"))

        insights_summary = cls(
            daily=daily,
            quality=quality,
            range_days=range_days,
            top_flows=top_flows,
            totals=totals,
        )

        insights_summary.additional_properties = d
        return insights_summary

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
