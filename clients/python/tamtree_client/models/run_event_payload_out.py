from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.run_event_payload_out_completion import RunEventPayloadOutCompletion
    from ..models.run_event_payload_out_messages_item import RunEventPayloadOutMessagesItem


T = TypeVar("T", bound="RunEventPayloadOut")


@_attrs_define
class RunEventPayloadOut:
    """OB-T2: the captured prompt and response behind one `llm_call` event —
    the ground truth when you are debugging why an agent said something
    strange. `truncated` marks a body that exceeded the capture size cap.

        Attributes:
            completion (RunEventPayloadOutCompletion):
            messages (list['RunEventPayloadOutMessagesItem']):
            model (str):
            provider (str):
            seq (int):
            truncated (bool):
    """

    completion: "RunEventPayloadOutCompletion"
    messages: list["RunEventPayloadOutMessagesItem"]
    model: str
    provider: str
    seq: int
    truncated: bool
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        completion = self.completion.to_dict()

        messages = []
        for messages_item_data in self.messages:
            messages_item = messages_item_data.to_dict()
            messages.append(messages_item)

        model = self.model

        provider = self.provider

        seq = self.seq

        truncated = self.truncated

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "completion": completion,
                "messages": messages,
                "model": model,
                "provider": provider,
                "seq": seq,
                "truncated": truncated,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.run_event_payload_out_completion import RunEventPayloadOutCompletion
        from ..models.run_event_payload_out_messages_item import RunEventPayloadOutMessagesItem

        d = dict(src_dict)
        completion = RunEventPayloadOutCompletion.from_dict(d.pop("completion"))

        messages = []
        _messages = d.pop("messages")
        for messages_item_data in _messages:
            messages_item = RunEventPayloadOutMessagesItem.from_dict(messages_item_data)

            messages.append(messages_item)

        model = d.pop("model")

        provider = d.pop("provider")

        seq = d.pop("seq")

        truncated = d.pop("truncated")

        run_event_payload_out = cls(
            completion=completion,
            messages=messages,
            model=model,
            provider=provider,
            seq=seq,
            truncated=truncated,
        )

        run_event_payload_out.additional_properties = d
        return run_event_payload_out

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
