from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="GrantEndpointOut")


@_attrs_define
class GrantEndpointOut:
    """
    Attributes:
        host (str):
        resources (list[str]):
        user_supplied (Union[Unset, bool]): True when the host is a `{param.…}` template the installer fills in later,
            rather than a fixed address. Shown rather than hidden: 'this package sends your data somewhere you will type in'
            is a trust fact, not an unknown. Default: False.
    """

    host: str
    resources: list[str]
    user_supplied: Union[Unset, bool] = False
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        host = self.host

        resources = self.resources

        user_supplied = self.user_supplied

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "host": host,
                "resources": resources,
            }
        )
        if user_supplied is not UNSET:
            field_dict["user_supplied"] = user_supplied

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        host = d.pop("host")

        resources = cast(list[str], d.pop("resources"))

        user_supplied = d.pop("user_supplied", UNSET)

        grant_endpoint_out = cls(
            host=host,
            resources=resources,
            user_supplied=user_supplied,
        )

        grant_endpoint_out.additional_properties = d
        return grant_endpoint_out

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
