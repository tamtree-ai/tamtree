from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..models.http_auth_spec_kind import HttpAuthSpecKind
from ..types import UNSET, Unset

T = TypeVar("T", bound="HttpAuthSpec")


@_attrs_define
class HttpAuthSpec:
    """Where a credential field is injected into the request (§17.3).

    Attributes:
        kind (HttpAuthSpecKind):
        credential_field (Union[Unset, str]):  Default: 'api_key'.
        name (Union[None, Unset, str]):
        password_field (Union[None, Unset, str]):
    """

    kind: HttpAuthSpecKind
    credential_field: Union[Unset, str] = "api_key"
    name: Union[None, Unset, str] = UNSET
    password_field: Union[None, Unset, str] = UNSET

    def to_dict(self) -> dict[str, Any]:
        kind = self.kind.value

        credential_field = self.credential_field

        name: Union[None, Unset, str]
        if isinstance(self.name, Unset):
            name = UNSET
        else:
            name = self.name

        password_field: Union[None, Unset, str]
        if isinstance(self.password_field, Unset):
            password_field = UNSET
        else:
            password_field = self.password_field

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "kind": kind,
            }
        )
        if credential_field is not UNSET:
            field_dict["credential_field"] = credential_field
        if name is not UNSET:
            field_dict["name"] = name
        if password_field is not UNSET:
            field_dict["password_field"] = password_field

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        kind = HttpAuthSpecKind(d.pop("kind"))

        credential_field = d.pop("credential_field", UNSET)

        def _parse_name(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        name = _parse_name(d.pop("name", UNSET))

        def _parse_password_field(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        password_field = _parse_password_field(d.pop("password_field", UNSET))

        http_auth_spec = cls(
            kind=kind,
            credential_field=credential_field,
            name=name,
            password_field=password_field,
        )

        return http_auth_spec
