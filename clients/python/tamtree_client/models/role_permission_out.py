from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="RolePermissionOut")


@_attrs_define
class RolePermissionOut:
    """
    Attributes:
        area (str):
        description (str):
        name (str):
        roles (list[str]):
        api_scope (Union[Unset, bool]):  Default: False.
    """

    area: str
    description: str
    name: str
    roles: list[str]
    api_scope: Union[Unset, bool] = False
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        area = self.area

        description = self.description

        name = self.name

        roles = self.roles

        api_scope = self.api_scope

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "area": area,
                "description": description,
                "name": name,
                "roles": roles,
            }
        )
        if api_scope is not UNSET:
            field_dict["api_scope"] = api_scope

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        area = d.pop("area")

        description = d.pop("description")

        name = d.pop("name")

        roles = cast(list[str], d.pop("roles"))

        api_scope = d.pop("api_scope", UNSET)

        role_permission_out = cls(
            area=area,
            description=description,
            name=name,
            roles=roles,
            api_scope=api_scope,
        )

        role_permission_out.additional_properties = d
        return role_permission_out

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
