from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="AgentSkillSummary")


@_attrs_define
class AgentSkillSummary:
    """
    Attributes:
        name (str):
        scan_status (str):
        skill_id (str):
        skill_version_id (str):
        version (int):
    """

    name: str
    scan_status: str
    skill_id: str
    skill_version_id: str
    version: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        scan_status = self.scan_status

        skill_id = self.skill_id

        skill_version_id = self.skill_version_id

        version = self.version

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "name": name,
                "scan_status": scan_status,
                "skill_id": skill_id,
                "skill_version_id": skill_version_id,
                "version": version,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        name = d.pop("name")

        scan_status = d.pop("scan_status")

        skill_id = d.pop("skill_id")

        skill_version_id = d.pop("skill_version_id")

        version = d.pop("version")

        agent_skill_summary = cls(
            name=name,
            scan_status=scan_status,
            skill_id=skill_id,
            skill_version_id=skill_version_id,
            version=version,
        )

        agent_skill_summary.additional_properties = d
        return agent_skill_summary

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
