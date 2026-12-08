import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

T = TypeVar("T", bound="ApiKeyIdentityOut")


@_attrs_define
class ApiKeyIdentityOut:
    """The calling key itself. Never its token or hash.

    Attributes:
        created_at (datetime.datetime):
        created_by (Union[None, str]):
        declared_scopes (list[str]):
        expires_at (Union[None, datetime.datetime]):
        id (str):
        name (str):
        prefix (str):
    """

    created_at: datetime.datetime
    created_by: Union[None, str]
    declared_scopes: list[str]
    expires_at: Union[None, datetime.datetime]
    id: str
    name: str
    prefix: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        created_at = self.created_at.isoformat()

        created_by: Union[None, str]
        created_by = self.created_by

        declared_scopes = self.declared_scopes

        expires_at: Union[None, str]
        if isinstance(self.expires_at, datetime.datetime):
            expires_at = self.expires_at.isoformat()
        else:
            expires_at = self.expires_at

        id = self.id

        name = self.name

        prefix = self.prefix

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "created_at": created_at,
                "created_by": created_by,
                "declared_scopes": declared_scopes,
                "expires_at": expires_at,
                "id": id,
                "name": name,
                "prefix": prefix,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        created_at = isoparse(d.pop("created_at"))

        def _parse_created_by(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        created_by = _parse_created_by(d.pop("created_by"))

        declared_scopes = cast(list[str], d.pop("declared_scopes"))

        def _parse_expires_at(data: object) -> Union[None, datetime.datetime]:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                expires_at_type_0 = isoparse(data)

                return expires_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, datetime.datetime], data)

        expires_at = _parse_expires_at(d.pop("expires_at"))

        id = d.pop("id")

        name = d.pop("name")

        prefix = d.pop("prefix")

        api_key_identity_out = cls(
            created_at=created_at,
            created_by=created_by,
            declared_scopes=declared_scopes,
            expires_at=expires_at,
            id=id,
            name=name,
            prefix=prefix,
        )

        api_key_identity_out.additional_properties = d
        return api_key_identity_out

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
