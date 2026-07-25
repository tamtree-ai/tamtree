from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="EgressPolicyBody")


@_attrs_define
class EgressPolicyBody:
    """
    Attributes:
        allow_full (Union[Unset, bool]):  Default: True.
        allowed_hosts (Union[Unset, list[str]]):
    """

    allow_full: Union[Unset, bool] = True
    allowed_hosts: Union[Unset, list[str]] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        allow_full = self.allow_full

        allowed_hosts: Union[Unset, list[str]] = UNSET
        if not isinstance(self.allowed_hosts, Unset):
            allowed_hosts = self.allowed_hosts

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if allow_full is not UNSET:
            field_dict["allow_full"] = allow_full
        if allowed_hosts is not UNSET:
            field_dict["allowed_hosts"] = allowed_hosts

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        allow_full = d.pop("allow_full", UNSET)

        allowed_hosts = cast(list[str], d.pop("allowed_hosts", UNSET))

        egress_policy_body = cls(
            allow_full=allow_full,
            allowed_hosts=allowed_hosts,
        )

        egress_policy_body.additional_properties = d
        return egress_policy_body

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
