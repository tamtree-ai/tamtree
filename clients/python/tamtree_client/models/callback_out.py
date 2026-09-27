import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..types import UNSET, Unset

T = TypeVar("T", bound="CallbackOut")


@_attrs_define
class CallbackOut:
    """A flow's callback. `secret` is filled in only by the call that made
    it (the first `PUT`, or `…/rotate`): it is shown once and is not
    readable afterwards.

        Attributes:
            created_at (datetime.datetime):
            enabled (bool):
            flow_id (str):
            updated_at (datetime.datetime):
            url (str):
            secret (Union[None, Unset, str]):
    """

    created_at: datetime.datetime
    enabled: bool
    flow_id: str
    updated_at: datetime.datetime
    url: str
    secret: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        created_at = self.created_at.isoformat()

        enabled = self.enabled

        flow_id = self.flow_id

        updated_at = self.updated_at.isoformat()

        url = self.url

        secret: Union[None, Unset, str]
        if isinstance(self.secret, Unset):
            secret = UNSET
        else:
            secret = self.secret

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "created_at": created_at,
                "enabled": enabled,
                "flow_id": flow_id,
                "updated_at": updated_at,
                "url": url,
            }
        )
        if secret is not UNSET:
            field_dict["secret"] = secret

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        created_at = isoparse(d.pop("created_at"))

        enabled = d.pop("enabled")

        flow_id = d.pop("flow_id")

        updated_at = isoparse(d.pop("updated_at"))

        url = d.pop("url")

        def _parse_secret(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        secret = _parse_secret(d.pop("secret", UNSET))

        callback_out = cls(
            created_at=created_at,
            enabled=enabled,
            flow_id=flow_id,
            updated_at=updated_at,
            url=url,
            secret=secret,
        )

        callback_out.additional_properties = d
        return callback_out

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
