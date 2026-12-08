import datetime
from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

T = TypeVar("T", bound="FlowOut")


@_attrs_define
class FlowOut:
    """
    Attributes:
        created_at (datetime.datetime):
        flow_type (str):
        id (str):
        name (str):
        task_queue (str):
        updated_at (datetime.datetime):
        version (int):
    """

    created_at: datetime.datetime
    flow_type: str
    id: str
    name: str
    task_queue: str
    updated_at: datetime.datetime
    version: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        created_at = self.created_at.isoformat()

        flow_type = self.flow_type

        id = self.id

        name = self.name

        task_queue = self.task_queue

        updated_at = self.updated_at.isoformat()

        version = self.version

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "created_at": created_at,
                "flow_type": flow_type,
                "id": id,
                "name": name,
                "task_queue": task_queue,
                "updated_at": updated_at,
                "version": version,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        created_at = isoparse(d.pop("created_at"))

        flow_type = d.pop("flow_type")

        id = d.pop("id")

        name = d.pop("name")

        task_queue = d.pop("task_queue")

        updated_at = isoparse(d.pop("updated_at"))

        version = d.pop("version")

        flow_out = cls(
            created_at=created_at,
            flow_type=flow_type,
            id=id,
            name=name,
            task_queue=task_queue,
            updated_at=updated_at,
            version=version,
        )

        flow_out.additional_properties = d
        return flow_out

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
