from collections.abc import Mapping
from typing import Any, TypeVar, Union

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="MeCapabilities")


@_attrs_define
class MeCapabilities:
    """
    Attributes:
        can_create_workspace (bool):
        can_change_email (Union[Unset, bool]):  Default: False.
    """

    can_create_workspace: bool
    can_change_email: Union[Unset, bool] = False
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        can_create_workspace = self.can_create_workspace

        can_change_email = self.can_change_email

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "can_create_workspace": can_create_workspace,
            }
        )
        if can_change_email is not UNSET:
            field_dict["can_change_email"] = can_change_email

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        can_create_workspace = d.pop("can_create_workspace")

        can_change_email = d.pop("can_change_email", UNSET)

        me_capabilities = cls(
            can_create_workspace=can_create_workspace,
            can_change_email=can_change_email,
        )

        me_capabilities.additional_properties = d
        return me_capabilities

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
