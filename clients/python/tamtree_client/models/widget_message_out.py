from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="WidgetMessageOut")


@_attrs_define
class WidgetMessageOut:
    """
    Attributes:
        disposition (str): How the message was handled: `started` (it began a turn), `resumed` (it answered the turn
            waiting on it) or `queued` (it waits behind the turn still running, as a turn of its own, `run_id`). An open set
            — treat an unknown value like `queued`.
        message_id (str):
        run_id (str):
        token (Union[None, Unset, str]):
    """

    disposition: str
    message_id: str
    run_id: str
    token: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        disposition = self.disposition

        message_id = self.message_id

        run_id = self.run_id

        token: Union[None, Unset, str]
        if isinstance(self.token, Unset):
            token = UNSET
        else:
            token = self.token

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "disposition": disposition,
                "message_id": message_id,
                "run_id": run_id,
            }
        )
        if token is not UNSET:
            field_dict["token"] = token

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        disposition = d.pop("disposition")

        message_id = d.pop("message_id")

        run_id = d.pop("run_id")

        def _parse_token(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        token = _parse_token(d.pop("token", UNSET))

        widget_message_out = cls(
            disposition=disposition,
            message_id=message_id,
            run_id=run_id,
            token=token,
        )

        widget_message_out.additional_properties = d
        return widget_message_out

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
