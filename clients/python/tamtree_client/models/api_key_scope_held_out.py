from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.api_key_scope_held_out_held import ApiKeyScopeHeldOutHeld
from ..types import UNSET, Unset

T = TypeVar("T", bound="ApiKeyScopeHeldOut")


@_attrs_define
class ApiKeyScopeHeldOut:
    """
    Attributes:
        held (ApiKeyScopeHeldOutHeld):
        scope (str):
        project_ids (Union[Unset, list[str]]):
    """

    held: ApiKeyScopeHeldOutHeld
    scope: str
    project_ids: Union[Unset, list[str]] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        held = self.held.value

        scope = self.scope

        project_ids: Union[Unset, list[str]] = UNSET
        if not isinstance(self.project_ids, Unset):
            project_ids = self.project_ids

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "held": held,
                "scope": scope,
            }
        )
        if project_ids is not UNSET:
            field_dict["project_ids"] = project_ids

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        held = ApiKeyScopeHeldOutHeld(d.pop("held"))

        scope = d.pop("scope")

        project_ids = cast(list[str], d.pop("project_ids", UNSET))

        api_key_scope_held_out = cls(
            held=held,
            scope=scope,
            project_ids=project_ids,
        )

        api_key_scope_held_out.additional_properties = d
        return api_key_scope_held_out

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
