from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="RegistryConfigOut")


@_attrs_define
class RegistryConfigOut:
    """The registry settings as read. `default_url` travels so the settings form can show what
    clearing the override would fall back to, without a second request.

        Attributes:
            default_url (str):
            enabled (bool):
            url (str):
            url_is_override (bool):
    """

    default_url: str
    enabled: bool
    url: str
    url_is_override: bool
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        default_url = self.default_url

        enabled = self.enabled

        url = self.url

        url_is_override = self.url_is_override

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "default_url": default_url,
                "enabled": enabled,
                "url": url,
                "url_is_override": url_is_override,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        default_url = d.pop("default_url")

        enabled = d.pop("enabled")

        url = d.pop("url")

        url_is_override = d.pop("url_is_override")

        registry_config_out = cls(
            default_url=default_url,
            enabled=enabled,
            url=url,
            url_is_override=url_is_override,
        )

        registry_config_out.additional_properties = d
        return registry_config_out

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
