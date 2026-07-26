from collections.abc import Mapping
from typing import Any, TypeVar, Union

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="CredentialRequirement")


@_attrs_define
class CredentialRequirement:
    """
    Attributes:
        type_ (str):
        required (Union[Unset, bool]):  Default: True.
    """

    type_: str
    required: Union[Unset, bool] = True

    def to_dict(self) -> dict[str, Any]:
        type_ = self.type_

        required = self.required

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "type": type_,
            }
        )
        if required is not UNSET:
            field_dict["required"] = required

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        type_ = d.pop("type")

        required = d.pop("required", UNSET)

        credential_requirement = cls(
            type_=type_,
            required=required,
        )

        return credential_requirement
