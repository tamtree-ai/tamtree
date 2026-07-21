from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="PrivacyEraseRequest")


@_attrs_define
class PrivacyEraseRequest:
    """
    Attributes:
        kb_document_ids (Union[Unset, list[str]]):
    """

    kb_document_ids: Union[Unset, list[str]] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        kb_document_ids: Union[Unset, list[str]] = UNSET
        if not isinstance(self.kb_document_ids, Unset):
            kb_document_ids = self.kb_document_ids

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if kb_document_ids is not UNSET:
            field_dict["kb_document_ids"] = kb_document_ids

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        kb_document_ids = cast(list[str], d.pop("kb_document_ids", UNSET))

        privacy_erase_request = cls(
            kb_document_ids=kb_document_ids,
        )

        privacy_erase_request.additional_properties = d
        return privacy_erase_request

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
