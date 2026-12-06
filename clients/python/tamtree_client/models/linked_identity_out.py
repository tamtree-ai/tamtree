import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

T = TypeVar("T", bound="LinkedIdentityOut")


@_attrs_define
class LinkedIdentityOut:
    """
    Attributes:
        email_at_link (Union[None, str]):
        id (str):
        issuer (str):
        last_login_at (Union[None, datetime.datetime]):
        linked_at (datetime.datetime):
        provider (str):
    """

    email_at_link: Union[None, str]
    id: str
    issuer: str
    last_login_at: Union[None, datetime.datetime]
    linked_at: datetime.datetime
    provider: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        email_at_link: Union[None, str]
        email_at_link = self.email_at_link

        id = self.id

        issuer = self.issuer

        last_login_at: Union[None, str]
        if isinstance(self.last_login_at, datetime.datetime):
            last_login_at = self.last_login_at.isoformat()
        else:
            last_login_at = self.last_login_at

        linked_at = self.linked_at.isoformat()

        provider = self.provider

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "email_at_link": email_at_link,
                "id": id,
                "issuer": issuer,
                "last_login_at": last_login_at,
                "linked_at": linked_at,
                "provider": provider,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)

        def _parse_email_at_link(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        email_at_link = _parse_email_at_link(d.pop("email_at_link"))

        id = d.pop("id")

        issuer = d.pop("issuer")

        def _parse_last_login_at(data: object) -> Union[None, datetime.datetime]:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                last_login_at_type_0 = isoparse(data)

                return last_login_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, datetime.datetime], data)

        last_login_at = _parse_last_login_at(d.pop("last_login_at"))

        linked_at = isoparse(d.pop("linked_at"))

        provider = d.pop("provider")

        linked_identity_out = cls(
            email_at_link=email_at_link,
            id=id,
            issuer=issuer,
            last_login_at=last_login_at,
            linked_at=linked_at,
            provider=provider,
        )

        linked_identity_out.additional_properties = d
        return linked_identity_out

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
