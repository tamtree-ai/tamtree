from collections.abc import Mapping
from typing import Any, TypeVar, Union

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.policy_preview_in_enforcement import PolicyPreviewInEnforcement
from ..types import UNSET, Unset

T = TypeVar("T", bound="PolicyPreviewIn")


@_attrs_define
class PolicyPreviewIn:
    """T2 (Trust Centre TC-D6): the wizard's "test it" step — a dry run of
    `policy_compliance` against a pasted reply, before the rule is saved.

        Attributes:
            content_md (str):
            name (str):
            sample_reply (str):
            enforcement (Union[Unset, PolicyPreviewInEnforcement]):  Default: PolicyPreviewInEnforcement.ADVISORY.
    """

    content_md: str
    name: str
    sample_reply: str
    enforcement: Union[Unset, PolicyPreviewInEnforcement] = PolicyPreviewInEnforcement.ADVISORY
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        content_md = self.content_md

        name = self.name

        sample_reply = self.sample_reply

        enforcement: Union[Unset, str] = UNSET
        if not isinstance(self.enforcement, Unset):
            enforcement = self.enforcement.value

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "content_md": content_md,
                "name": name,
                "sample_reply": sample_reply,
            }
        )
        if enforcement is not UNSET:
            field_dict["enforcement"] = enforcement

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        content_md = d.pop("content_md")

        name = d.pop("name")

        sample_reply = d.pop("sample_reply")

        _enforcement = d.pop("enforcement", UNSET)
        enforcement: Union[Unset, PolicyPreviewInEnforcement]
        if isinstance(_enforcement, Unset):
            enforcement = UNSET
        else:
            enforcement = PolicyPreviewInEnforcement(_enforcement)

        policy_preview_in = cls(
            content_md=content_md,
            name=name,
            sample_reply=sample_reply,
            enforcement=enforcement,
        )

        policy_preview_in.additional_properties = d
        return policy_preview_in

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
