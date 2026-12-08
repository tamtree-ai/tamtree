from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.catalog_entry import CatalogEntry
    from ..models.catalog_federation_out import CatalogFederationOut


T = TypeVar("T", bound="CatalogPage")


@_attrs_define
class CatalogPage:
    """
    Attributes:
        items (list['CatalogEntry']):
        federation (Union[Unset, CatalogFederationOut]): The catalog's degraded states as a value the frontend switches
            on, rather
            than something it infers from an empty list. "Off" and "empty" are
            different pages and the user is owed the difference.
    """

    items: list["CatalogEntry"]
    federation: Union[Unset, "CatalogFederationOut"] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        items = []
        for items_item_data in self.items:
            items_item = items_item_data.to_dict()
            items.append(items_item)

        federation: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.federation, Unset):
            federation = self.federation.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "items": items,
            }
        )
        if federation is not UNSET:
            field_dict["federation"] = federation

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.catalog_entry import CatalogEntry
        from ..models.catalog_federation_out import CatalogFederationOut

        d = dict(src_dict)
        items = []
        _items = d.pop("items")
        for items_item_data in _items:
            items_item = CatalogEntry.from_dict(items_item_data)

            items.append(items_item)

        _federation = d.pop("federation", UNSET)
        federation: Union[Unset, CatalogFederationOut]
        if isinstance(_federation, Unset):
            federation = UNSET
        else:
            federation = CatalogFederationOut.from_dict(_federation)

        catalog_page = cls(
            items=items,
            federation=federation,
        )

        catalog_page.additional_properties = d
        return catalog_page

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
