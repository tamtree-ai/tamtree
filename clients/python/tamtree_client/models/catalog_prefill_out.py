from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="CatalogPrefillOut")


@_attrs_define
class CatalogPrefillOut:
    """The derived catalog metadata, handed over as the modal's starting form values. Every
    field is editable there, and what comes back is `PublishRequest.catalog`.

        Attributes:
            category (str):
            integrations (list[str]):
            primitives (list[str]):
            setup_minutes (int):
            summary (str):
            tags (list[str]):
            title (str):
    """

    category: str
    integrations: list[str]
    primitives: list[str]
    setup_minutes: int
    summary: str
    tags: list[str]
    title: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        category = self.category

        integrations = self.integrations

        primitives = self.primitives

        setup_minutes = self.setup_minutes

        summary = self.summary

        tags = self.tags

        title = self.title

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "category": category,
                "integrations": integrations,
                "primitives": primitives,
                "setup_minutes": setup_minutes,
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

        integrations = cast(list[str], d.pop("integrations"))

        primitives = cast(list[str], d.pop("primitives"))

        setup_minutes = d.pop("setup_minutes")

        summary = d.pop("summary")

        tags = cast(list[str], d.pop("tags"))

        title = d.pop("title")

        catalog_prefill_out = cls(
            category=category,
            integrations=integrations,
            primitives=primitives,
            setup_minutes=setup_minutes,
            summary=summary,
            tags=tags,
            title=title,
        )

        catalog_prefill_out.additional_properties = d
        return catalog_prefill_out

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
