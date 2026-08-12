from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.scaffold_tier_out import ScaffoldTierOut


T = TypeVar("T", bound="ScaffoldFamilyOut")


@_attrs_define
class ScaffoldFamilyOut:
    """
    Attributes:
        family (str): The URL-facing family name — the entry-point group without `tamtree.`.
        group (str): The entry-point group itself, e.g. `tamtree.nodes`.
        tiers (list['ScaffoldTierOut']):
    """

    family: str
    group: str
    tiers: list["ScaffoldTierOut"]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        family = self.family

        group = self.group

        tiers = []
        for tiers_item_data in self.tiers:
            tiers_item = tiers_item_data.to_dict()
            tiers.append(tiers_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "family": family,
                "group": group,
                "tiers": tiers,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.scaffold_tier_out import ScaffoldTierOut

        d = dict(src_dict)
        family = d.pop("family")

        group = d.pop("group")

        tiers = []
        _tiers = d.pop("tiers")
        for tiers_item_data in _tiers:
            tiers_item = ScaffoldTierOut.from_dict(tiers_item_data)

            tiers.append(tiers_item)

        scaffold_family_out = cls(
            family=family,
            group=group,
            tiers=tiers,
        )

        scaffold_family_out.additional_properties = d
        return scaffold_family_out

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
