from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.asset_out import AssetOut


T = TypeVar("T", bound="AssetTrashPage")


@_attrs_define
class AssetTrashPage:
    """The trash, most recently deleted first. `total_files`/`total_bytes`
    cover the whole trash, not the page; the bytes still count toward the
    storage meter until the purge (D6).

        Attributes:
            items (list['AssetOut']):
            purge_after_days (int):
            total_bytes (int):
            total_files (int):
    """

    items: list["AssetOut"]
    purge_after_days: int
    total_bytes: int
    total_files: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        items = []
        for items_item_data in self.items:
            items_item = items_item_data.to_dict()
            items.append(items_item)

        purge_after_days = self.purge_after_days

        total_bytes = self.total_bytes

        total_files = self.total_files

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "items": items,
                "purge_after_days": purge_after_days,
                "total_bytes": total_bytes,
                "total_files": total_files,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.asset_out import AssetOut

        d = dict(src_dict)
        items = []
        _items = d.pop("items")
        for items_item_data in _items:
            items_item = AssetOut.from_dict(items_item_data)

            items.append(items_item)

        purge_after_days = d.pop("purge_after_days")

        total_bytes = d.pop("total_bytes")

        total_files = d.pop("total_files")

        asset_trash_page = cls(
            items=items,
            purge_after_days=purge_after_days,
            total_bytes=total_bytes,
            total_files=total_files,
        )

        asset_trash_page.additional_properties = d
        return asset_trash_page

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
