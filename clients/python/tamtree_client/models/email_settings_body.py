from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..models.email_settings_body_security import EmailSettingsBodySecurity
from ..types import UNSET, Unset

T = TypeVar("T", bound="EmailSettingsBody")


@_attrs_define
class EmailSettingsBody:
    """
    Attributes:
        from_address (str):
        host (str):
        port (int):
        from_name (Union[Unset, str]):  Default: ''.
        password (Union[None, Unset, str]):
        security (Union[Unset, EmailSettingsBodySecurity]):  Default: EmailSettingsBodySecurity.STARTTLS.
        username (Union[Unset, str]):  Default: ''.
    """

    from_address: str
    host: str
    port: int
    from_name: Union[Unset, str] = ""
    password: Union[None, Unset, str] = UNSET
    security: Union[Unset, EmailSettingsBodySecurity] = EmailSettingsBodySecurity.STARTTLS
    username: Union[Unset, str] = ""

    def to_dict(self) -> dict[str, Any]:
        from_address = self.from_address

        host = self.host

        port = self.port

        from_name = self.from_name

        password: Union[None, Unset, str]
        if isinstance(self.password, Unset):
            password = UNSET
        else:
            password = self.password

        security: Union[Unset, str] = UNSET
        if not isinstance(self.security, Unset):
            security = self.security.value

        username = self.username

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "from_address": from_address,
                "host": host,
                "port": port,
            }
        )
        if from_name is not UNSET:
            field_dict["from_name"] = from_name
        if password is not UNSET:
            field_dict["password"] = password
        if security is not UNSET:
            field_dict["security"] = security
        if username is not UNSET:
            field_dict["username"] = username

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        from_address = d.pop("from_address")

        host = d.pop("host")

        port = d.pop("port")

        from_name = d.pop("from_name", UNSET)

        def _parse_password(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        password = _parse_password(d.pop("password", UNSET))

        _security = d.pop("security", UNSET)
        security: Union[Unset, EmailSettingsBodySecurity]
        if isinstance(_security, Unset):
            security = UNSET
        else:
            security = EmailSettingsBodySecurity(_security)

        username = d.pop("username", UNSET)

        email_settings_body = cls(
            from_address=from_address,
            host=host,
            port=port,
            from_name=from_name,
            password=password,
            security=security,
            username=username,
        )

        return email_settings_body
