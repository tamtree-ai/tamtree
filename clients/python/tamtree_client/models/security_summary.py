from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="SecuritySummary")


@_attrs_define
class SecuritySummary:
    """What the importer confirms before installing (§17.9 security pass).

    Attributes:
        code_nodes (list[str]):
        policies_installed_as_advisory (list[str]):
        skills_scanned_async (list[str]):
        tools_expected (list[str]):
    """

    code_nodes: list[str]
    policies_installed_as_advisory: list[str]
    skills_scanned_async: list[str]
    tools_expected: list[str]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        code_nodes = self.code_nodes

        policies_installed_as_advisory = self.policies_installed_as_advisory

        skills_scanned_async = self.skills_scanned_async

        tools_expected = self.tools_expected

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "code_nodes": code_nodes,
                "policies_installed_as_advisory": policies_installed_as_advisory,
                "skills_scanned_async": skills_scanned_async,
                "tools_expected": tools_expected,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        code_nodes = cast(list[str], d.pop("code_nodes"))

        policies_installed_as_advisory = cast(list[str], d.pop("policies_installed_as_advisory"))

        skills_scanned_async = cast(list[str], d.pop("skills_scanned_async"))

        tools_expected = cast(list[str], d.pop("tools_expected"))

        security_summary = cls(
            code_nodes=code_nodes,
            policies_installed_as_advisory=policies_installed_as_advisory,
            skills_scanned_async=skills_scanned_async,
            tools_expected=tools_expected,
        )

        security_summary.additional_properties = d
        return security_summary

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
