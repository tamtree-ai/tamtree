import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

if TYPE_CHECKING:
    from ..models.scan_finding_out import ScanFindingOut


T = TypeVar("T", bound="SkillOut")


@_attrs_define
class SkillOut:
    """
    Attributes:
        content_md (str):
        created_at (datetime.datetime):
        description (str):
        id (str):
        name (str):
        scan_findings (list['ScanFindingOut']):
        scan_status (str):
        skill_version_id (str):
        updated_at (datetime.datetime):
        version (int):
    """

    content_md: str
    created_at: datetime.datetime
    description: str
    id: str
    name: str
    scan_findings: list["ScanFindingOut"]
    scan_status: str
    skill_version_id: str
    updated_at: datetime.datetime
    version: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        content_md = self.content_md

        created_at = self.created_at.isoformat()

        description = self.description

        id = self.id

        name = self.name

        scan_findings = []
        for scan_findings_item_data in self.scan_findings:
            scan_findings_item = scan_findings_item_data.to_dict()
            scan_findings.append(scan_findings_item)

        scan_status = self.scan_status

        skill_version_id = self.skill_version_id

        updated_at = self.updated_at.isoformat()

        version = self.version

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "content_md": content_md,
                "created_at": created_at,
                "description": description,
                "id": id,
                "name": name,
                "scan_findings": scan_findings,
                "scan_status": scan_status,
                "skill_version_id": skill_version_id,
                "updated_at": updated_at,
                "version": version,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.scan_finding_out import ScanFindingOut

        d = dict(src_dict)
        content_md = d.pop("content_md")

        created_at = isoparse(d.pop("created_at"))

        description = d.pop("description")

        id = d.pop("id")

        name = d.pop("name")

        scan_findings = []
        _scan_findings = d.pop("scan_findings")
        for scan_findings_item_data in _scan_findings:
            scan_findings_item = ScanFindingOut.from_dict(scan_findings_item_data)

            scan_findings.append(scan_findings_item)

        scan_status = d.pop("scan_status")

        skill_version_id = d.pop("skill_version_id")

        updated_at = isoparse(d.pop("updated_at"))

        version = d.pop("version")

        skill_out = cls(
            content_md=content_md,
            created_at=created_at,
            description=description,
            id=id,
            name=name,
            scan_findings=scan_findings,
            scan_status=scan_status,
            skill_version_id=skill_version_id,
            updated_at=updated_at,
            version=version,
        )

        skill_out.additional_properties = d
        return skill_out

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
