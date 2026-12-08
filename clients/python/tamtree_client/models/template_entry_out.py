from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="TemplateEntryOut")


@_attrs_define
class TemplateEntryOut:
    """
    Attributes:
        category (str):
        id (str):
        integrations (list[str]):
        name (str):
        summary (str):
        tags (list[str]):
        title (str):
    """

    category: str
    id: str
    integrations: list[str]
    name: str
    summary: str
    tags: list[str]
    title: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        category = self.category

        id = self.id

        integrations = self.integrations

        name = self.name

        summary = self.summary

        tags = self.tags

        title = self.title

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "category": category,
                "id": id,
                "integrations": integrations,
                "name": name,
                "summary": summary,
                "tags": tags,
                "title": title,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        category = d.pop("category")

        id = d.pop("id")

        integrations = cast(list[str], d.pop("integrations"))

        name = d.pop("name")

        summary = d.pop("summary")

        tags = cast(list[str], d.pop("tags"))

        title = d.pop("title")

        template_entry_out = cls(
            category=category,
            id=id,
            integrations=integrations,
            name=name,
            summary=summary,
            tags=tags,
            title=title,
        )

        template_entry_out.additional_properties = d
        return template_entry_out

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
