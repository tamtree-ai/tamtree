from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.stage_ref import StageRef


T = TypeVar("T", bound="KbQueryPipeline")


@_attrs_define
class KbQueryPipeline:
    """D3: what a search of this KB does before it retrieves.

    `transforms` run in order (`condense` first if it is used: it rewrites the
    question the others then vary). `profile` is the chat model they call, `""`
    for the workspace default. `weight` is this KB's share in a federated
    search's fusion.

        Attributes:
            profile (Union[Unset, str]):  Default: ''.
            transforms (Union[Unset, list['StageRef']]):
            weight (Union[Unset, float]):  Default: 1.0.
    """

    profile: Union[Unset, str] = ""
    transforms: Union[Unset, list["StageRef"]] = UNSET
    weight: Union[Unset, float] = 1.0
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        profile = self.profile

        transforms: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.transforms, Unset):
            transforms = []
            for transforms_item_data in self.transforms:
                transforms_item = transforms_item_data.to_dict()
                transforms.append(transforms_item)

        weight = self.weight

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if profile is not UNSET:
            field_dict["profile"] = profile
        if transforms is not UNSET:
            field_dict["transforms"] = transforms
        if weight is not UNSET:
            field_dict["weight"] = weight

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.stage_ref import StageRef

        d = dict(src_dict)
        profile = d.pop("profile", UNSET)

        transforms = []
        _transforms = d.pop("transforms", UNSET)
        for transforms_item_data in _transforms or []:
            transforms_item = StageRef.from_dict(transforms_item_data)

            transforms.append(transforms_item)

        weight = d.pop("weight", UNSET)

        kb_query_pipeline = cls(
            profile=profile,
            transforms=transforms,
            weight=weight,
        )

        kb_query_pipeline.additional_properties = d
        return kb_query_pipeline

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
