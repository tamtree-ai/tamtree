from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="ConversationMessageAccepted")


@_attrs_define
class ConversationMessageAccepted:
    """`run_id` is the run that answers the message — for a `queued` message,
    its own run, which starts when the turn in front of it ends.

        Attributes:
            disposition (str): How the message was handled: `started` (it began a turn), `resumed` (it answered the turn
                waiting on it) or `queued` (it waits behind the turn still running, as a turn of its own, `run_id`). An open set
                — treat an unknown value like `queued`.
            message_id (str):
            run_id (str):
    """

    disposition: str
    message_id: str
    run_id: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        disposition = self.disposition

        message_id = self.message_id

        run_id = self.run_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "disposition": disposition,
                "message_id": message_id,
                "run_id": run_id,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        disposition = d.pop("disposition")

        message_id = d.pop("message_id")

        run_id = d.pop("run_id")

        conversation_message_accepted = cls(
            disposition=disposition,
            message_id=message_id,
            run_id=run_id,
        )

        conversation_message_accepted.additional_properties = d
        return conversation_message_accepted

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
