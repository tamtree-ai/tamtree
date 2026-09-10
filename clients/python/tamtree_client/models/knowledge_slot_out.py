from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="KnowledgeSlotOut")


@_attrs_define
class KnowledgeSlotOut:
    """
    Attributes:
        description (str):
        embedder (Union[None, str]):
        slot (str):
    """

    description: str
    embedder: Union[None, str]
    slot: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        description = self.description

        embedder: Union[None, str]
        embedder = self.embedder

        slot = self.slot

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "description": description,
                "embedder": embedder,
                "slot": slot,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        description = d.pop("description")

        def _parse_embedder(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        embedder = _parse_embedder(d.pop("embedder"))

        slot = d.pop("slot")

        knowledge_slot_out = cls(
            description=description,
            embedder=embedder,
            slot=slot,
        )

        knowledge_slot_out.additional_properties = d
        return knowledge_slot_out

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
