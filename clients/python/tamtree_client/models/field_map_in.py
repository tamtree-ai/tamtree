from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="FieldMapIn")


@_attrs_define
class FieldMapIn:
    """Which record fields to search on, and which to keep as filters (P4.1).

    Both lists are the user's own picks from the preview endpoint's field list,
    so nothing is validated against a schema here — the file is the schema, and
    a key that has since disappeared from it simply contributes nothing to the
    records that lack it.

        Attributes:
            embed (Union[Unset, list[str]]):
            metadata (Union[Unset, list[str]]):
    """

    embed: Union[Unset, list[str]] = UNSET
    metadata: Union[Unset, list[str]] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        embed: Union[Unset, list[str]] = UNSET
        if not isinstance(self.embed, Unset):
            embed = self.embed

        metadata: Union[Unset, list[str]] = UNSET
        if not isinstance(self.metadata, Unset):
            metadata = self.metadata

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if embed is not UNSET:
            field_dict["embed"] = embed
        if metadata is not UNSET:
            field_dict["metadata"] = metadata

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        embed = cast(list[str], d.pop("embed", UNSET))

        metadata = cast(list[str], d.pop("metadata", UNSET))

        field_map_in = cls(
            embed=embed,
            metadata=metadata,
        )

        field_map_in.additional_properties = d
        return field_map_in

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
