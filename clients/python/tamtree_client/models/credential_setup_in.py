from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="CredentialSetupIn")


@_attrs_define
class CredentialSetupIn:
    """
    Attributes:
        type_ (str):
        name (Union[None, Unset, str]):
    """

    type_: str
    name: Union[None, Unset, str] = UNSET

    def to_dict(self) -> dict[str, Any]:
        type_ = self.type_

        name: Union[None, Unset, str]
        if isinstance(self.name, Unset):
            name = UNSET
        else:
            name = self.name

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "type": type_,
            }
        )
        if name is not UNSET:
            field_dict["name"] = name

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        type_ = d.pop("type")

        def _parse_name(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        name = _parse_name(d.pop("name", UNSET))

        credential_setup_in = cls(
            type_=type_,
            name=name,
        )

        return credential_setup_in
