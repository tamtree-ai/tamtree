import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

T = TypeVar("T", bound="WorkspaceTemplateOut")


@_attrs_define
class WorkspaceTemplateOut:
    """
    Attributes:
        id (str):
        name (str):
        published_at (datetime.datetime):
        published_by (Union[None, str]):
        slug (str):
        updated_at (datetime.datetime):
        version (str):
    """

    id: str
    name: str
    published_at: datetime.datetime
    published_by: Union[None, str]
    slug: str
    updated_at: datetime.datetime
    version: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        name = self.name

        published_at = self.published_at.isoformat()

        published_by: Union[None, str]
        published_by = self.published_by

        slug = self.slug

        updated_at = self.updated_at.isoformat()

        version = self.version

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "name": name,
                "published_at": published_at,
                "published_by": published_by,
                "slug": slug,
                "updated_at": updated_at,
                "version": version,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        id = d.pop("id")

        name = d.pop("name")

        published_at = isoparse(d.pop("published_at"))

        def _parse_published_by(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        published_by = _parse_published_by(d.pop("published_by"))

        slug = d.pop("slug")

        updated_at = isoparse(d.pop("updated_at"))

        version = d.pop("version")

        workspace_template_out = cls(
            id=id,
            name=name,
            published_at=published_at,
            published_by=published_by,
            slug=slug,
            updated_at=updated_at,
            version=version,
        )

        workspace_template_out.additional_properties = d
        return workspace_template_out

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
