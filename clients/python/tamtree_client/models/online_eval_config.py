from collections.abc import Mapping
from typing import Any, TypeVar, Union

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="OnlineEvalConfig")


@_attrs_define
class OnlineEvalConfig:
    """
    Attributes:
        drift_delta (Union[Unset, float]):  Default: 0.1.
        sample_pct (Union[Unset, float]):  Default: 0.0.
    """

    drift_delta: Union[Unset, float] = 0.1
    sample_pct: Union[Unset, float] = 0.0
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        drift_delta = self.drift_delta

        sample_pct = self.sample_pct

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if drift_delta is not UNSET:
            field_dict["drift_delta"] = drift_delta
        if sample_pct is not UNSET:
            field_dict["sample_pct"] = sample_pct

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        drift_delta = d.pop("drift_delta", UNSET)

        sample_pct = d.pop("sample_pct", UNSET)

        online_eval_config = cls(
            drift_delta=drift_delta,
            sample_pct=sample_pct,
        )

        online_eval_config.additional_properties = d
        return online_eval_config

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
