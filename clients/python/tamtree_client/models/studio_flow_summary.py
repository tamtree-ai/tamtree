import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Literal, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..models.studio_flow_summary_flow_type import StudioFlowSummaryFlowType
from ..models.studio_flow_summary_publish_status import StudioFlowSummaryPublishStatus
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.edit_lock_out import EditLockOut
    from ..models.flow_tag_out import FlowTagOut


T = TypeVar("T", bound="StudioFlowSummary")


@_attrs_define
class StudioFlowSummary:
    """A flow as a list shows it: everything `StudioFlowOut` carries except the
    draft definition, which can be large and which no list renders (R13). The
    list's one use of it, the step count, is sent as `step_count`.

    `publish_status` reflects the latest version's promotion state (P7.5):
    `idle` (published/none), `pending_gate` (a publish is running its gate),
    or `blocked` (the last publish attempt failed its gate). The per-suite
    breakdown lives on `GET /flows/{id}/publish-status`.

        Attributes:
            created_at (datetime.datetime):
            flow_type (StudioFlowSummaryFlowType):
            id (str):
            is_active (bool):
            name (str):
            published_version (int):
            updated_at (datetime.datetime):
            description (Union[None, Unset, str]):
            draft_revision_id (Union[None, Unset, str]):
            edit_lock (Union['EditLockOut', None, Unset]):
            folder_id (Union[None, Unset, str]):
            has_subworkflow_trigger (Union[Unset, bool]):  Default: False.
            managed_by (Union[Literal['code'], None, Unset]):
            publish_status (Union[Unset, StudioFlowSummaryPublishStatus]):  Default: StudioFlowSummaryPublishStatus.IDLE.
            step_count (Union[Unset, int]):  Default: 0.
            sub_workflow_ids (Union[Unset, list[str]]):
            tags (Union[Unset, list['FlowTagOut']]):
            template_install_id (Union[None, Unset, str]):
            template_package_name (Union[None, Unset, str]):
    """

    created_at: datetime.datetime
    flow_type: StudioFlowSummaryFlowType
    id: str
    is_active: bool
    name: str
    published_version: int
    updated_at: datetime.datetime
    description: Union[None, Unset, str] = UNSET
    draft_revision_id: Union[None, Unset, str] = UNSET
    edit_lock: Union["EditLockOut", None, Unset] = UNSET
    folder_id: Union[None, Unset, str] = UNSET
    has_subworkflow_trigger: Union[Unset, bool] = False
    managed_by: Union[Literal["code"], None, Unset] = UNSET
    publish_status: Union[Unset, StudioFlowSummaryPublishStatus] = StudioFlowSummaryPublishStatus.IDLE
    step_count: Union[Unset, int] = 0
    sub_workflow_ids: Union[Unset, list[str]] = UNSET
    tags: Union[Unset, list["FlowTagOut"]] = UNSET
    template_install_id: Union[None, Unset, str] = UNSET
    template_package_name: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.edit_lock_out import EditLockOut

        created_at = self.created_at.isoformat()

        flow_type = self.flow_type.value

        id = self.id

        is_active = self.is_active

        name = self.name

        published_version = self.published_version

        updated_at = self.updated_at.isoformat()

        description: Union[None, Unset, str]
        if isinstance(self.description, Unset):
            description = UNSET
        else:
            description = self.description

        draft_revision_id: Union[None, Unset, str]
        if isinstance(self.draft_revision_id, Unset):
            draft_revision_id = UNSET
        else:
            draft_revision_id = self.draft_revision_id

        edit_lock: Union[None, Unset, dict[str, Any]]
        if isinstance(self.edit_lock, Unset):
            edit_lock = UNSET
        elif isinstance(self.edit_lock, EditLockOut):
            edit_lock = self.edit_lock.to_dict()
        else:
            edit_lock = self.edit_lock

        folder_id: Union[None, Unset, str]
        if isinstance(self.folder_id, Unset):
            folder_id = UNSET
        else:
            folder_id = self.folder_id

        has_subworkflow_trigger = self.has_subworkflow_trigger

        managed_by: Union[Literal["code"], None, Unset]
        if isinstance(self.managed_by, Unset):
            managed_by = UNSET
        else:
            managed_by = self.managed_by

        publish_status: Union[Unset, str] = UNSET
        if not isinstance(self.publish_status, Unset):
            publish_status = self.publish_status.value

        step_count = self.step_count

        sub_workflow_ids: Union[Unset, list[str]] = UNSET
        if not isinstance(self.sub_workflow_ids, Unset):
            sub_workflow_ids = self.sub_workflow_ids

        tags: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.tags, Unset):
            tags = []
            for tags_item_data in self.tags:
                tags_item = tags_item_data.to_dict()
                tags.append(tags_item)

        template_install_id: Union[None, Unset, str]
        if isinstance(self.template_install_id, Unset):
            template_install_id = UNSET
        else:
            template_install_id = self.template_install_id

        template_package_name: Union[None, Unset, str]
        if isinstance(self.template_package_name, Unset):
            template_package_name = UNSET
        else:
            template_package_name = self.template_package_name

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "created_at": created_at,
                "flow_type": flow_type,
                "id": id,
                "is_active": is_active,
                "name": name,
                "published_version": published_version,
                "updated_at": updated_at,
            }
        )
        if description is not UNSET:
            field_dict["description"] = description
        if draft_revision_id is not UNSET:
            field_dict["draft_revision_id"] = draft_revision_id
        if edit_lock is not UNSET:
            field_dict["edit_lock"] = edit_lock
        if folder_id is not UNSET:
            field_dict["folder_id"] = folder_id
        if has_subworkflow_trigger is not UNSET:
            field_dict["has_subworkflow_trigger"] = has_subworkflow_trigger
        if managed_by is not UNSET:
            field_dict["managed_by"] = managed_by
        if publish_status is not UNSET:
            field_dict["publish_status"] = publish_status
        if step_count is not UNSET:
            field_dict["step_count"] = step_count
        if sub_workflow_ids is not UNSET:
            field_dict["sub_workflow_ids"] = sub_workflow_ids
        if tags is not UNSET:
            field_dict["tags"] = tags
        if template_install_id is not UNSET:
            field_dict["template_install_id"] = template_install_id
        if template_package_name is not UNSET:
            field_dict["template_package_name"] = template_package_name

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.edit_lock_out import EditLockOut
        from ..models.flow_tag_out import FlowTagOut

        d = dict(src_dict)
        created_at = isoparse(d.pop("created_at"))

        flow_type = StudioFlowSummaryFlowType(d.pop("flow_type"))

        id = d.pop("id")

        is_active = d.pop("is_active")

        name = d.pop("name")

        published_version = d.pop("published_version")

        updated_at = isoparse(d.pop("updated_at"))

        def _parse_description(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        description = _parse_description(d.pop("description", UNSET))

        def _parse_draft_revision_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        draft_revision_id = _parse_draft_revision_id(d.pop("draft_revision_id", UNSET))

        def _parse_edit_lock(data: object) -> Union["EditLockOut", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                edit_lock_type_0 = EditLockOut.from_dict(data)

                return edit_lock_type_0
            except:  # noqa: E722
                pass
            return cast(Union["EditLockOut", None, Unset], data)

        edit_lock = _parse_edit_lock(d.pop("edit_lock", UNSET))

        def _parse_folder_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        folder_id = _parse_folder_id(d.pop("folder_id", UNSET))

        has_subworkflow_trigger = d.pop("has_subworkflow_trigger", UNSET)

        def _parse_managed_by(data: object) -> Union[Literal["code"], None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            managed_by_type_0 = cast(Literal["code"], data)
            if managed_by_type_0 != "code":
                raise ValueError(f"managed_by_type_0 must match const 'code', got '{managed_by_type_0}'")
            return managed_by_type_0
            return cast(Union[Literal["code"], None, Unset], data)

        managed_by = _parse_managed_by(d.pop("managed_by", UNSET))

        _publish_status = d.pop("publish_status", UNSET)
        publish_status: Union[Unset, StudioFlowSummaryPublishStatus]
        if isinstance(_publish_status, Unset):
            publish_status = UNSET
        else:
            publish_status = StudioFlowSummaryPublishStatus(_publish_status)

        step_count = d.pop("step_count", UNSET)

        sub_workflow_ids = cast(list[str], d.pop("sub_workflow_ids", UNSET))

        tags = []
        _tags = d.pop("tags", UNSET)
        for tags_item_data in _tags or []:
            tags_item = FlowTagOut.from_dict(tags_item_data)

            tags.append(tags_item)

        def _parse_template_install_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        template_install_id = _parse_template_install_id(d.pop("template_install_id", UNSET))

        def _parse_template_package_name(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        template_package_name = _parse_template_package_name(d.pop("template_package_name", UNSET))

        studio_flow_summary = cls(
            created_at=created_at,
            flow_type=flow_type,
            id=id,
            is_active=is_active,
            name=name,
            published_version=published_version,
            updated_at=updated_at,
            description=description,
            draft_revision_id=draft_revision_id,
            edit_lock=edit_lock,
            folder_id=folder_id,
            has_subworkflow_trigger=has_subworkflow_trigger,
            managed_by=managed_by,
            publish_status=publish_status,
            step_count=step_count,
            sub_workflow_ids=sub_workflow_ids,
            tags=tags,
            template_install_id=template_install_id,
            template_package_name=template_package_name,
        )

        studio_flow_summary.additional_properties = d
        return studio_flow_summary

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
