from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="AppRuntimeChannelIn")


@_attrs_define
class AppRuntimeChannelIn:
    """The one thing about a runtime an admin can change today.

    Limits (`cpu_millis`, `memory_mb`, `max_timeout_s`, `idle_gc_seconds`) land
    with D-RT4's product review at batch 6 and deliberately have no surface yet:
    the columns exist with defaults, and a knob shipped before the decision is a
    knob shipped without a maximum.

        Attributes:
            release_channel (str):
    """

    release_channel: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        release_channel = self.release_channel

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "release_channel": release_channel,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        release_channel = d.pop("release_channel")

        app_runtime_channel_in = cls(
            release_channel=release_channel,
        )

        app_runtime_channel_in.additional_properties = d
        return app_runtime_channel_in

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
