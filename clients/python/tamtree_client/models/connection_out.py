import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..models.connection_out_health import ConnectionOutHealth
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.connection_out_params import ConnectionOutParams


T = TypeVar("T", bound="ConnectionOut")


@_attrs_define
class ConnectionOut:
    """
    Attributes:
        created_at (datetime.datetime):
        credential_id (Union[None, str]):
        id (str):
        name (str):
        params (ConnectionOutParams):
        provider (str):
        updated_at (datetime.datetime):
        health (Union[Unset, ConnectionOutHealth]):  Default: ConnectionOutHealth.HEALTHY.
    """

    created_at: datetime.datetime
    credential_id: Union[None, str]
    id: str
    name: str
    params: "ConnectionOutParams"
    provider: str
    updated_at: datetime.datetime
    health: Union[Unset, ConnectionOutHealth] = ConnectionOutHealth.HEALTHY
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        created_at = self.created_at.isoformat()

        credential_id: Union[None, str]
        credential_id = self.credential_id

        id = self.id

        name = self.name

        params = self.params.to_dict()

        provider = self.provider

        updated_at = self.updated_at.isoformat()

        health: Union[Unset, str] = UNSET
        if not isinstance(self.health, Unset):
            health = self.health.value

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "created_at": created_at,
                "credential_id": credential_id,
                "id": id,
                "name": name,
                "params": params,
                "provider": provider,
                "updated_at": updated_at,
            }
        )
        if health is not UNSET:
            field_dict["health"] = health

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.connection_out_params import ConnectionOutParams

        d = dict(src_dict)
        created_at = isoparse(d.pop("created_at"))

        def _parse_credential_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        credential_id = _parse_credential_id(d.pop("credential_id"))

        id = d.pop("id")

        name = d.pop("name")

        params = ConnectionOutParams.from_dict(d.pop("params"))

        provider = d.pop("provider")

        updated_at = isoparse(d.pop("updated_at"))

        _health = d.pop("health", UNSET)
        health: Union[Unset, ConnectionOutHealth]
        if isinstance(_health, Unset):
            health = UNSET
        else:
            health = ConnectionOutHealth(_health)

        connection_out = cls(
            created_at=created_at,
            credential_id=credential_id,
            id=id,
            name=name,
            params=params,
            provider=provider,
            updated_at=updated_at,
            health=health,
        )

        connection_out.additional_properties = d
        return connection_out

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
