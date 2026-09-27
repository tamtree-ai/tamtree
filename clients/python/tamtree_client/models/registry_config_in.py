from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="RegistryConfigIn")


@_attrs_define
class RegistryConfigIn:
    """
    Attributes:
        enabled (bool):
        url (Union[None, Unset, str]):
    """

    enabled: bool
    url: Union[None, Unset, str] = UNSET

    def to_dict(self) -> dict[str, Any]:
        enabled = self.enabled

        url: Union[None, Unset, str]
        if isinstance(self.url, Unset):
            url = UNSET
        else:
            url = self.url

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "enabled": enabled,
            }
        )
        if url is not UNSET:
            field_dict["url"] = url

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        enabled = d.pop("enabled")

        def _parse_url(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        url = _parse_url(d.pop("url", UNSET))

        registry_config_in = cls(
            enabled=enabled,
            url=url,
        )

        return registry_config_in
