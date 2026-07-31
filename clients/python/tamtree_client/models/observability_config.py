from collections.abc import Mapping
from typing import Any, TypeVar, Union

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="ObservabilityConfig")


@_attrs_define
class ObservabilityConfig:
    """The two workspace-level decisions (OB-D5).

    Attributes:
        capture_prompts (Union[Unset, bool]):  Default: False.
        retention_days (Union[Unset, int]):  Default: 30.
    """

    capture_prompts: Union[Unset, bool] = False
    retention_days: Union[Unset, int] = 30
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        capture_prompts = self.capture_prompts

        retention_days = self.retention_days

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if capture_prompts is not UNSET:
            field_dict["capture_prompts"] = capture_prompts
        if retention_days is not UNSET:
            field_dict["retention_days"] = retention_days

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        capture_prompts = d.pop("capture_prompts", UNSET)

        retention_days = d.pop("retention_days", UNSET)

        observability_config = cls(
            capture_prompts=capture_prompts,
            retention_days=retention_days,
        )

        observability_config.additional_properties = d
        return observability_config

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
