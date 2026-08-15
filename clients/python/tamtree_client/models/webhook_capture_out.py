from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="WebhookCaptureOut")


@_attrs_define
class WebhookCaptureOut:
    """T3.7: the state of one step's "listen for a test event" window.

    Attributes:
        armed (bool):
        captured_at (Union[None, Unset, str]):
        expired (Union[Unset, bool]):  Default: False.
        expires_at (Union[None, Unset, str]):
        payload (Union[Any, None, Unset]):
        url (Union[None, Unset, str]):
    """

    armed: bool
    captured_at: Union[None, Unset, str] = UNSET
    expired: Union[Unset, bool] = False
    expires_at: Union[None, Unset, str] = UNSET
    payload: Union[Any, None, Unset] = UNSET
    url: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        armed = self.armed

        captured_at: Union[None, Unset, str]
        if isinstance(self.captured_at, Unset):
            captured_at = UNSET
        else:
            captured_at = self.captured_at

        expired = self.expired

        expires_at: Union[None, Unset, str]
        if isinstance(self.expires_at, Unset):
            expires_at = UNSET
        else:
            expires_at = self.expires_at

        payload: Union[Any, None, Unset]
        if isinstance(self.payload, Unset):
            payload = UNSET
        else:
            payload = self.payload

        url: Union[None, Unset, str]
        if isinstance(self.url, Unset):
            url = UNSET
        else:
            url = self.url

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "armed": armed,
            }
        )
        if captured_at is not UNSET:
            field_dict["captured_at"] = captured_at
        if expired is not UNSET:
            field_dict["expired"] = expired
        if expires_at is not UNSET:
            field_dict["expires_at"] = expires_at
        if payload is not UNSET:
            field_dict["payload"] = payload
        if url is not UNSET:
            field_dict["url"] = url

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        armed = d.pop("armed")

        def _parse_captured_at(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        captured_at = _parse_captured_at(d.pop("captured_at", UNSET))

        expired = d.pop("expired", UNSET)

        def _parse_expires_at(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        expires_at = _parse_expires_at(d.pop("expires_at", UNSET))

        def _parse_payload(data: object) -> Union[Any, None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[Any, None, Unset], data)

        payload = _parse_payload(d.pop("payload", UNSET))

        def _parse_url(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        url = _parse_url(d.pop("url", UNSET))

        webhook_capture_out = cls(
            armed=armed,
            captured_at=captured_at,
            expired=expired,
            expires_at=expires_at,
            payload=payload,
            url=url,
        )

        webhook_capture_out.additional_properties = d
        return webhook_capture_out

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
