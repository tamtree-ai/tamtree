from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="ModelCollectionMemberOut")


@_attrs_define
class ModelCollectionMemberOut:
    """A member, flattened with the profile fields the picker rows show.
    `position` 0 is the collection's default.

        Attributes:
            modality (str):
            model (str):
            name (str):
            position (int):
            profile_id (str):
            provider (str):
    """

    modality: str
    model: str
    name: str
    position: int
    profile_id: str
    provider: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        modality = self.modality

        model = self.model

        name = self.name

        position = self.position

        profile_id = self.profile_id

        provider = self.provider

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "modality": modality,
                "model": model,
                "name": name,
                "position": position,
                "profile_id": profile_id,
                "provider": provider,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        modality = d.pop("modality")

        model = d.pop("model")

        name = d.pop("name")

        position = d.pop("position")

        profile_id = d.pop("profile_id")

        provider = d.pop("provider")

        model_collection_member_out = cls(
            modality=modality,
            model=model,
            name=name,
            position=position,
            profile_id=profile_id,
            provider=provider,
        )

        model_collection_member_out.additional_properties = d
        return model_collection_member_out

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
