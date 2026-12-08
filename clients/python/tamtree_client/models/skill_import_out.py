from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.skill_out import SkillOut


T = TypeVar("T", bound="SkillImportOut")


@_attrs_define
class SkillImportOut:
    """
    Attributes:
        created (list[str]):
        items (list['SkillOut']):
        updated (list[str]):
    """

    created: list[str]
    items: list["SkillOut"]
    updated: list[str]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        created = self.created

        items = []
        for items_item_data in self.items:
            items_item = items_item_data.to_dict()
            items.append(items_item)

        updated = self.updated

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "created": created,
                "items": items,
                "updated": updated,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.skill_out import SkillOut

        d = dict(src_dict)
        created = cast(list[str], d.pop("created"))

        items = []
        _items = d.pop("items")
        for items_item_data in _items:
            items_item = SkillOut.from_dict(items_item_data)

            items.append(items_item)

        updated = cast(list[str], d.pop("updated"))

        skill_import_out = cls(
            created=created,
            items=items,
            updated=updated,
        )

        skill_import_out.additional_properties = d
        return skill_import_out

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
