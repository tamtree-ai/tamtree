import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

if TYPE_CHECKING:
    from ..models.model_collection_member_out import ModelCollectionMemberOut


T = TypeVar("T", bound="ModelCollectionOut")


@_attrs_define
class ModelCollectionOut:
    """
    Attributes:
        builtin (Union[None, str]):
        created_at (datetime.datetime):
        description (str):
        id (str):
        members (list['ModelCollectionMemberOut']):
        modality (str):
        name (str):
        slug (str):
        updated_at (datetime.datetime):
        used_by_agents (int):
    """

    builtin: Union[None, str]
    created_at: datetime.datetime
    description: str
    id: str
    members: list["ModelCollectionMemberOut"]
    modality: str
    name: str
    slug: str
    updated_at: datetime.datetime
    used_by_agents: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        builtin: Union[None, str]
        builtin = self.builtin

        created_at = self.created_at.isoformat()

        description = self.description

        id = self.id

        members = []
        for members_item_data in self.members:
            members_item = members_item_data.to_dict()
            members.append(members_item)

        modality = self.modality

        name = self.name

        slug = self.slug

        updated_at = self.updated_at.isoformat()

        used_by_agents = self.used_by_agents

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "builtin": builtin,
                "created_at": created_at,
                "description": description,
                "id": id,
                "members": members,
                "modality": modality,
                "name": name,
                "slug": slug,
                "updated_at": updated_at,
                "used_by_agents": used_by_agents,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.model_collection_member_out import ModelCollectionMemberOut

        d = dict(src_dict)

        def _parse_builtin(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        builtin = _parse_builtin(d.pop("builtin"))

        created_at = isoparse(d.pop("created_at"))

        description = d.pop("description")

        id = d.pop("id")

        members = []
        _members = d.pop("members")
        for members_item_data in _members:
            members_item = ModelCollectionMemberOut.from_dict(members_item_data)

            members.append(members_item)

        modality = d.pop("modality")

        name = d.pop("name")

        slug = d.pop("slug")

        updated_at = isoparse(d.pop("updated_at"))

        used_by_agents = d.pop("used_by_agents")

        model_collection_out = cls(
            builtin=builtin,
            created_at=created_at,
            description=description,
            id=id,
            members=members,
            modality=modality,
            name=name,
            slug=slug,
            updated_at=updated_at,
            used_by_agents=used_by_agents,
        )

        model_collection_out.additional_properties = d
        return model_collection_out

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
