import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.scan_finding_out import ScanFindingOut
    from ..models.skill_source_out import SkillSourceOut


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
        attached_agents (Union[Unset, int]):  Default: 0.
        source (Union['SkillSourceOut', None, Unset]):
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
    attached_agents: Union[Unset, int] = 0
    source: Union["SkillSourceOut", None, Unset] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.skill_source_out import SkillSourceOut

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

        attached_agents = self.attached_agents

        source: Union[None, Unset, dict[str, Any]]
        if isinstance(self.source, Unset):
            source = UNSET
        elif isinstance(self.source, SkillSourceOut):
            source = self.source.to_dict()
        else:
            source = self.source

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
        if attached_agents is not UNSET:
            field_dict["attached_agents"] = attached_agents
        if source is not UNSET:
            field_dict["source"] = source

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.scan_finding_out import ScanFindingOut
        from ..models.skill_source_out import SkillSourceOut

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

        attached_agents = d.pop("attached_agents", UNSET)

        def _parse_source(data: object) -> Union["SkillSourceOut", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                source_type_0 = SkillSourceOut.from_dict(data)

                return source_type_0
            except:  # noqa: E722
                pass
            return cast(Union["SkillSourceOut", None, Unset], data)

        source = _parse_source(d.pop("source", UNSET))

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
            attached_agents=attached_agents,
            source=source,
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
