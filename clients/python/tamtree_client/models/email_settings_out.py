import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..types import UNSET, Unset

T = TypeVar("T", bound="EmailSettingsOut")


@_attrs_define
class EmailSettingsOut:
    """
    Attributes:
        configured (bool):
        allowed_ports (Union[Unset, list[int]]):
        from_address (Union[Unset, str]):  Default: ''.
        from_name (Union[Unset, str]):  Default: ''.
        has_password (Union[Unset, bool]):  Default: False.
        host (Union[Unset, str]):  Default: ''.
        instance_fallback (Union[Unset, bool]):  Default: False.
        instance_from_address (Union[Unset, str]):  Default: ''.
        port (Union[Unset, int]):  Default: 587.
        security (Union[Unset, str]):  Default: 'starttls'.
        updated_at (Union[None, Unset, datetime.datetime]):
        username (Union[Unset, str]):  Default: ''.
    """

    configured: bool
    allowed_ports: Union[Unset, list[int]] = UNSET
    from_address: Union[Unset, str] = ""
    from_name: Union[Unset, str] = ""
    has_password: Union[Unset, bool] = False
    host: Union[Unset, str] = ""
    instance_fallback: Union[Unset, bool] = False
    instance_from_address: Union[Unset, str] = ""
    port: Union[Unset, int] = 587
    security: Union[Unset, str] = "starttls"
    updated_at: Union[None, Unset, datetime.datetime] = UNSET
    username: Union[Unset, str] = ""
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        configured = self.configured

        allowed_ports: Union[Unset, list[int]] = UNSET
        if not isinstance(self.allowed_ports, Unset):
            allowed_ports = self.allowed_ports

        from_address = self.from_address

        from_name = self.from_name

        has_password = self.has_password

        host = self.host

        instance_fallback = self.instance_fallback

        instance_from_address = self.instance_from_address

        port = self.port

        security = self.security

        updated_at: Union[None, Unset, str]
        if isinstance(self.updated_at, Unset):
            updated_at = UNSET
        elif isinstance(self.updated_at, datetime.datetime):
            updated_at = self.updated_at.isoformat()
        else:
            updated_at = self.updated_at

        username = self.username

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "configured": configured,
            }
        )
        if allowed_ports is not UNSET:
            field_dict["allowed_ports"] = allowed_ports
        if from_address is not UNSET:
            field_dict["from_address"] = from_address
        if from_name is not UNSET:
            field_dict["from_name"] = from_name
        if has_password is not UNSET:
            field_dict["has_password"] = has_password
        if host is not UNSET:
            field_dict["host"] = host
        if instance_fallback is not UNSET:
            field_dict["instance_fallback"] = instance_fallback
        if instance_from_address is not UNSET:
            field_dict["instance_from_address"] = instance_from_address
        if port is not UNSET:
            field_dict["port"] = port
        if security is not UNSET:
            field_dict["security"] = security
        if updated_at is not UNSET:
            field_dict["updated_at"] = updated_at
        if username is not UNSET:
            field_dict["username"] = username

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        configured = d.pop("configured")

        allowed_ports = cast(list[int], d.pop("allowed_ports", UNSET))

        from_address = d.pop("from_address", UNSET)

        from_name = d.pop("from_name", UNSET)

        has_password = d.pop("has_password", UNSET)

        host = d.pop("host", UNSET)

        instance_fallback = d.pop("instance_fallback", UNSET)

        instance_from_address = d.pop("instance_from_address", UNSET)

        port = d.pop("port", UNSET)

        security = d.pop("security", UNSET)

        def _parse_updated_at(data: object) -> Union[None, Unset, datetime.datetime]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                updated_at_type_0 = isoparse(data)

                return updated_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, datetime.datetime], data)

        updated_at = _parse_updated_at(d.pop("updated_at", UNSET))

        username = d.pop("username", UNSET)

        email_settings_out = cls(
            configured=configured,
            allowed_ports=allowed_ports,
            from_address=from_address,
            from_name=from_name,
            has_password=has_password,
            host=host,
            instance_fallback=instance_fallback,
            instance_from_address=instance_from_address,
            port=port,
            security=security,
            updated_at=updated_at,
            username=username,
        )

        email_settings_out.additional_properties = d
        return email_settings_out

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
