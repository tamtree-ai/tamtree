from collections.abc import Mapping
from typing import Any, TypeVar, Union

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.policy_create_enforcement import PolicyCreateEnforcement
from ..types import UNSET, Unset

T = TypeVar("T", bound="PolicyCreate")


@_attrs_define
class PolicyCreate:
    """
    Attributes:
        name (str):
        content_md (Union[Unset, str]):  Default: ''.
        enforcement (Union[Unset, PolicyCreateEnforcement]):  Default: PolicyCreateEnforcement.ADVISORY.
    """

    name: str
    content_md: Union[Unset, str] = ""
    enforcement: Union[Unset, PolicyCreateEnforcement] = PolicyCreateEnforcement.ADVISORY
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        content_md = self.content_md

        enforcement: Union[Unset, str] = UNSET
        if not isinstance(self.enforcement, Unset):
            enforcement = self.enforcement.value

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "name": name,
            }
        )
        if content_md is not UNSET:
            field_dict["content_md"] = content_md
        if enforcement is not UNSET:
            field_dict["enforcement"] = enforcement

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        name = d.pop("name")

        content_md = d.pop("content_md", UNSET)

        _enforcement = d.pop("enforcement", UNSET)
        enforcement: Union[Unset, PolicyCreateEnforcement]
        if isinstance(_enforcement, Unset):
            enforcement = UNSET
        else:
            enforcement = PolicyCreateEnforcement(_enforcement)

        policy_create = cls(
            name=name,
            content_md=content_md,
            enforcement=enforcement,
        )

        policy_create.additional_properties = d
        return policy_create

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
