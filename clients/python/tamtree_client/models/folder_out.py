import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

T = TypeVar("T", bound="FolderOut")


@_attrs_define
class FolderOut:
    """
    Attributes:
        created_at (datetime.datetime):
        id (str):
        name (str):
        parent_id (Union[None, str]):
        project_id (Union[None, str]):
        updated_at (datetime.datetime):
    """

    created_at: datetime.datetime
    id: str
    name: str
    parent_id: Union[None, str]
    project_id: Union[None, str]
    updated_at: datetime.datetime
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        created_at = self.created_at.isoformat()

        id = self.id

        name = self.name

        parent_id: Union[None, str]
        parent_id = self.parent_id

        project_id: Union[None, str]
        project_id = self.project_id

        updated_at = self.updated_at.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "created_at": created_at,
                "id": id,
                "name": name,
                "parent_id": parent_id,
                "project_id": project_id,
                "updated_at": updated_at,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        created_at = isoparse(d.pop("created_at"))

        id = d.pop("id")

        name = d.pop("name")

        def _parse_parent_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        parent_id = _parse_parent_id(d.pop("parent_id"))

        def _parse_project_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        project_id = _parse_project_id(d.pop("project_id"))

        updated_at = isoparse(d.pop("updated_at"))

        folder_out = cls(
            created_at=created_at,
            id=id,
            name=name,
            parent_id=parent_id,
            project_id=project_id,
            updated_at=updated_at,
        )

        folder_out.additional_properties = d
        return folder_out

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
