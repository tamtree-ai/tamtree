import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..types import UNSET, Unset

T = TypeVar("T", bound="GuardrailDriftAlertOut")


@_attrs_define
class GuardrailDriftAlertOut:
    """One firing rate that has moved, as the Trust page reads it.

    Attributes:
        baseline_rate (float):
        detector (str):
        events (int):
        first_alerted_at (datetime.datetime):
        flow_id (str):
        flow_version (int):
        rate (float):
        runs (int):
        flow_name (Union[None, Unset, str]):
    """

    baseline_rate: float
    detector: str
    events: int
    first_alerted_at: datetime.datetime
    flow_id: str
    flow_version: int
    rate: float
    runs: int
    flow_name: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        baseline_rate = self.baseline_rate

        detector = self.detector

        events = self.events

        first_alerted_at = self.first_alerted_at.isoformat()

        flow_id = self.flow_id

        flow_version = self.flow_version

        rate = self.rate

        runs = self.runs

        flow_name: Union[None, Unset, str]
        if isinstance(self.flow_name, Unset):
            flow_name = UNSET
        else:
            flow_name = self.flow_name

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "baseline_rate": baseline_rate,
                "detector": detector,
                "events": events,
                "first_alerted_at": first_alerted_at,
                "flow_id": flow_id,
                "flow_version": flow_version,
                "rate": rate,
                "runs": runs,
            }
        )
        if flow_name is not UNSET:
            field_dict["flow_name"] = flow_name

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        baseline_rate = d.pop("baseline_rate")

        detector = d.pop("detector")

        events = d.pop("events")

        first_alerted_at = isoparse(d.pop("first_alerted_at"))

        flow_id = d.pop("flow_id")

        flow_version = d.pop("flow_version")

        rate = d.pop("rate")

        runs = d.pop("runs")

        def _parse_flow_name(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        flow_name = _parse_flow_name(d.pop("flow_name", UNSET))

        guardrail_drift_alert_out = cls(
            baseline_rate=baseline_rate,
            detector=detector,
            events=events,
            first_alerted_at=first_alerted_at,
            flow_id=flow_id,
            flow_version=flow_version,
            rate=rate,
            runs=runs,
            flow_name=flow_name,
        )

        guardrail_drift_alert_out.additional_properties = d
        return guardrail_drift_alert_out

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
