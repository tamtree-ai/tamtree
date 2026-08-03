from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.policy_update_enforcement_type_0 import PolicyUpdateEnforcementType0
from ..types import UNSET, Unset

T = TypeVar("T", bound="PolicyUpdate")


@_attrs_define
class PolicyUpdate:
    """
    Attributes:
        content_md (Union[None, Unset, str]):
        enabled (Union[None, Unset, bool]):
        enforcement (Union[None, PolicyUpdateEnforcementType0, Unset]):
        name (Union[None, Unset, str]):
    """

    content_md: Union[None, Unset, str] = UNSET
    enabled: Union[None, Unset, bool] = UNSET
    enforcement: Union[None, PolicyUpdateEnforcementType0, Unset] = UNSET
    name: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        content_md: Union[None, Unset, str]
        if isinstance(self.content_md, Unset):
            content_md = UNSET
        else:
            content_md = self.content_md

        enabled: Union[None, Unset, bool]
        if isinstance(self.enabled, Unset):
            enabled = UNSET
        else:
            enabled = self.enabled

        enforcement: Union[None, Unset, str]
        if isinstance(self.enforcement, Unset):
            enforcement = UNSET
        elif isinstance(self.enforcement, PolicyUpdateEnforcementType0):
            enforcement = self.enforcement.value
        else:
            enforcement = self.enforcement

        name: Union[None, Unset, str]
        if isinstance(self.name, Unset):
            name = UNSET
        else:
            name = self.name

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if content_md is not UNSET:
            field_dict["content_md"] = content_md
        if enabled is not UNSET:
            field_dict["enabled"] = enabled
        if enforcement is not UNSET:
            field_dict["enforcement"] = enforcement
        if name is not UNSET:
            field_dict["name"] = name

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)

        def _parse_content_md(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        content_md = _parse_content_md(d.pop("content_md", UNSET))

        def _parse_enabled(data: object) -> Union[None, Unset, bool]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, bool], data)

        enabled = _parse_enabled(d.pop("enabled", UNSET))

        def _parse_enforcement(data: object) -> Union[None, PolicyUpdateEnforcementType0, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                enforcement_type_0 = PolicyUpdateEnforcementType0(data)

                return enforcement_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, PolicyUpdateEnforcementType0, Unset], data)

        enforcement = _parse_enforcement(d.pop("enforcement", UNSET))

        def _parse_name(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        name = _parse_name(d.pop("name", UNSET))

        policy_update = cls(
            content_md=content_md,
            enabled=enabled,
            enforcement=enforcement,
            name=name,
        )

        policy_update.additional_properties = d
        return policy_update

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
