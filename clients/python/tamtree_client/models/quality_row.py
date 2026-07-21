from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="QualityRow")


@_attrs_define
class QualityRow:
    """
    Attributes:
        avg_score (float):
        day (str):
        drift_alert (bool):
        flow_id (str):
        flow_version (int):
        name (str):
        sample_count (int):
    """

    avg_score: float
    day: str
    drift_alert: bool
    flow_id: str
    flow_version: int
    name: str
    sample_count: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        avg_score = self.avg_score

        day = self.day

        drift_alert = self.drift_alert

        flow_id = self.flow_id

        flow_version = self.flow_version

        name = self.name

        sample_count = self.sample_count

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "avg_score": avg_score,
                "day": day,
                "drift_alert": drift_alert,
                "flow_id": flow_id,
                "flow_version": flow_version,
                "name": name,
                "sample_count": sample_count,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        avg_score = d.pop("avg_score")

        day = d.pop("day")

        drift_alert = d.pop("drift_alert")

        flow_id = d.pop("flow_id")

        flow_version = d.pop("flow_version")

        name = d.pop("name")

        sample_count = d.pop("sample_count")

        quality_row = cls(
            avg_score=avg_score,
            day=day,
            drift_alert=drift_alert,
            flow_id=flow_id,
            flow_version=flow_version,
            name=name,
            sample_count=sample_count,
        )

        quality_row.additional_properties = d
        return quality_row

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
