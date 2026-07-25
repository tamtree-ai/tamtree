import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..models.invite_created_role import InviteCreatedRole

T = TypeVar("T", bound="InviteCreated")


@_attrs_define
class InviteCreated:
    """
    Attributes:
        accepted_at (Union[None, datetime.datetime]):
        created_at (datetime.datetime):
        email (str):
        expires_at (datetime.datetime):
        id (str):
        revoked_at (Union[None, datetime.datetime]):
        role (InviteCreatedRole):
        token (str):
    """

    accepted_at: Union[None, datetime.datetime]
    created_at: datetime.datetime
    email: str
    expires_at: datetime.datetime
    id: str
    revoked_at: Union[None, datetime.datetime]
    role: InviteCreatedRole
    token: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        accepted_at: Union[None, str]
        if isinstance(self.accepted_at, datetime.datetime):
            accepted_at = self.accepted_at.isoformat()
        else:
            accepted_at = self.accepted_at

        created_at = self.created_at.isoformat()

        email = self.email

        expires_at = self.expires_at.isoformat()

        id = self.id

        revoked_at: Union[None, str]
        if isinstance(self.revoked_at, datetime.datetime):
            revoked_at = self.revoked_at.isoformat()
        else:
            revoked_at = self.revoked_at

        role = self.role.value

        token = self.token

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "accepted_at": accepted_at,
                "created_at": created_at,
                "email": email,
                "expires_at": expires_at,
                "id": id,
                "revoked_at": revoked_at,
                "role": role,
                "token": token,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)

        def _parse_accepted_at(data: object) -> Union[None, datetime.datetime]:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                accepted_at_type_0 = isoparse(data)

                return accepted_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, datetime.datetime], data)

        accepted_at = _parse_accepted_at(d.pop("accepted_at"))

        created_at = isoparse(d.pop("created_at"))

        email = d.pop("email")

        expires_at = isoparse(d.pop("expires_at"))

        id = d.pop("id")

        def _parse_revoked_at(data: object) -> Union[None, datetime.datetime]:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                revoked_at_type_0 = isoparse(data)

                return revoked_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, datetime.datetime], data)

        revoked_at = _parse_revoked_at(d.pop("revoked_at"))

        role = InviteCreatedRole(d.pop("role"))

        token = d.pop("token")

        invite_created = cls(
            accepted_at=accepted_at,
            created_at=created_at,
            email=email,
            expires_at=expires_at,
            id=id,
            revoked_at=revoked_at,
            role=role,
            token=token,
        )

        invite_created.additional_properties = d
        return invite_created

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
