from collections.abc import Mapping
from typing import Any, TypeVar, Union

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="GuardrailDriftConfig")


@_attrs_define
class GuardrailDriftConfig:
    """Drift-alert thresholds, per workspace (the online-config shape).

    `window_days` is both the comparison window and the baseline window: the
    rate over the last N days against the N days before those. `factor` is how
    much higher the current rate must be, and `min_events` is the floor below
    which a rate is arithmetic rather than a signal.

        Attributes:
            factor (Union[Unset, float]):  Default: 2.0.
            min_events (Union[Unset, int]):  Default: 10.
            window_days (Union[Unset, int]):  Default: 7.
    """

    factor: Union[Unset, float] = 2.0
    min_events: Union[Unset, int] = 10
    window_days: Union[Unset, int] = 7
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        factor = self.factor

        min_events = self.min_events

        window_days = self.window_days

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if factor is not UNSET:
            field_dict["factor"] = factor
        if min_events is not UNSET:
            field_dict["min_events"] = min_events
        if window_days is not UNSET:
            field_dict["window_days"] = window_days

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        factor = d.pop("factor", UNSET)

        min_events = d.pop("min_events", UNSET)

        window_days = d.pop("window_days", UNSET)

        guardrail_drift_config = cls(
            factor=factor,
            min_events=min_events,
            window_days=window_days,
        )

        guardrail_drift_config.additional_properties = d
        return guardrail_drift_config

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
