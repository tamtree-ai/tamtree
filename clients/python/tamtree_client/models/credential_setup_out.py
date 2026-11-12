from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="CredentialSetupOut")


@_attrs_define
class CredentialSetupOut:
    """Where a person finishes the credential. The secret is typed (or the
    OAuth consent given) in the studio, never through this API — open the link,
    then poll `GET /v1/credentials` for the new one.

        Attributes:
            message (str):
            setup_url (str):
            type_ (str):
    """

    message: str
    setup_url: str
    type_: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        message = self.message

        setup_url = self.setup_url

        type_ = self.type_

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "message": message,
                "setup_url": setup_url,
                "type": type_,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        message = d.pop("message")

        setup_url = d.pop("setup_url")

        type_ = d.pop("type")

        credential_setup_out = cls(
            message=message,
            setup_url=setup_url,
            type_=type_,
        )

        credential_setup_out.additional_properties = d
        return credential_setup_out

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
