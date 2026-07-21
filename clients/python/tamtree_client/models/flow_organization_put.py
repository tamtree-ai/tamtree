from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="FlowOrganizationPut")


@_attrs_define
class FlowOrganizationPut:
    """Full-set semantics (P9.3): `folder_id: null` unfiles the flow and
    `tag_ids` replaces the tag set — no tri-state merge.

        Attributes:
            folder_id (Union[None, Unset, str]):
            tag_ids (Union[Unset, list[str]]):
    """

    folder_id: Union[None, Unset, str] = UNSET
    tag_ids: Union[Unset, list[str]] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        folder_id: Union[None, Unset, str]
        if isinstance(self.folder_id, Unset):
            folder_id = UNSET
        else:
            folder_id = self.folder_id

        tag_ids: Union[Unset, list[str]] = UNSET
        if not isinstance(self.tag_ids, Unset):
            tag_ids = self.tag_ids

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if folder_id is not UNSET:
            field_dict["folder_id"] = folder_id
        if tag_ids is not UNSET:
            field_dict["tag_ids"] = tag_ids

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)

        def _parse_folder_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        folder_id = _parse_folder_id(d.pop("folder_id", UNSET))

        tag_ids = cast(list[str], d.pop("tag_ids", UNSET))

        flow_organization_put = cls(
            folder_id=folder_id,
            tag_ids=tag_ids,
        )

        flow_organization_put.additional_properties = d
        return flow_organization_put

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
