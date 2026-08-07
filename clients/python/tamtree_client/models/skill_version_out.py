import datetime
from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

T = TypeVar("T", bound="SkillVersionOut")


@_attrs_define
class SkillVersionOut:
    """
    Attributes:
        created_at (datetime.datetime):
        description (str):
        is_active (bool):
        scan_status (str):
        skill_version_id (str):
        version (int):
    """

    created_at: datetime.datetime
    description: str
    is_active: bool
    scan_status: str
    skill_version_id: str
    version: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        created_at = self.created_at.isoformat()

        description = self.description

        is_active = self.is_active

        scan_status = self.scan_status

        skill_version_id = self.skill_version_id

        version = self.version

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "created_at": created_at,
                "description": description,
                "is_active": is_active,
                "scan_status": scan_status,
                "skill_version_id": skill_version_id,
                "version": version,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        created_at = isoparse(d.pop("created_at"))

        description = d.pop("description")

        is_active = d.pop("is_active")

        scan_status = d.pop("scan_status")

        skill_version_id = d.pop("skill_version_id")

        version = d.pop("version")

        skill_version_out = cls(
            created_at=created_at,
            description=description,
            is_active=is_active,
            scan_status=scan_status,
            skill_version_id=skill_version_id,
            version=version,
        )

        skill_version_out.additional_properties = d
        return skill_version_out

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
