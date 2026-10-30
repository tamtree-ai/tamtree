import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..types import UNSET, Unset

T = TypeVar("T", bound="CredentialMetaOut")


@_attrs_define
class CredentialMetaOut:
    """
    Attributes:
        created_at (datetime.datetime):
        has_secret (bool):
        id (str):
        name (str):
        type_ (str):
        updated_at (datetime.datetime):
        auth_kind (Union[None, Unset, str]):
        oauth_status (Union[None, Unset, str]):
        setup_pending (Union[None, Unset, str]):
    """

    created_at: datetime.datetime
    has_secret: bool
    id: str
    name: str
    type_: str
    updated_at: datetime.datetime
    auth_kind: Union[None, Unset, str] = UNSET
    oauth_status: Union[None, Unset, str] = UNSET
    setup_pending: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        created_at = self.created_at.isoformat()

        has_secret = self.has_secret

        id = self.id

        name = self.name

        type_ = self.type_

        updated_at = self.updated_at.isoformat()

        auth_kind: Union[None, Unset, str]
        if isinstance(self.auth_kind, Unset):
            auth_kind = UNSET
        else:
            auth_kind = self.auth_kind

        oauth_status: Union[None, Unset, str]
        if isinstance(self.oauth_status, Unset):
            oauth_status = UNSET
        else:
            oauth_status = self.oauth_status

        setup_pending: Union[None, Unset, str]
        if isinstance(self.setup_pending, Unset):
            setup_pending = UNSET
        else:
            setup_pending = self.setup_pending

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "created_at": created_at,
                "has_secret": has_secret,
                "id": id,
                "name": name,
                "type": type_,
                "updated_at": updated_at,
            }
        )
        if auth_kind is not UNSET:
            field_dict["auth_kind"] = auth_kind
        if oauth_status is not UNSET:
            field_dict["oauth_status"] = oauth_status
        if setup_pending is not UNSET:
            field_dict["setup_pending"] = setup_pending

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        created_at = isoparse(d.pop("created_at"))

        has_secret = d.pop("has_secret")

        id = d.pop("id")

        name = d.pop("name")

        type_ = d.pop("type")

        updated_at = isoparse(d.pop("updated_at"))

        def _parse_auth_kind(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        auth_kind = _parse_auth_kind(d.pop("auth_kind", UNSET))

        def _parse_oauth_status(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        oauth_status = _parse_oauth_status(d.pop("oauth_status", UNSET))

        def _parse_setup_pending(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        setup_pending = _parse_setup_pending(d.pop("setup_pending", UNSET))

        credential_meta_out = cls(
            created_at=created_at,
            has_secret=has_secret,
            id=id,
            name=name,
            type_=type_,
            updated_at=updated_at,
            auth_kind=auth_kind,
            oauth_status=oauth_status,
            setup_pending=setup_pending,
        )

        credential_meta_out.additional_properties = d
        return credential_meta_out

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
