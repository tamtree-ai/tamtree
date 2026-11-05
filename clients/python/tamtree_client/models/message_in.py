from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.message_in_decision_type_0 import MessageInDecisionType0
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.message_in_edited_args_type_0 import MessageInEditedArgsType0


T = TypeVar("T", bound="MessageIn")


@_attrs_define
class MessageIn:
    """A chat reply, or — for a run parked on a §6.8 approval gate — an
    explicit decision (`content` doubles as the reject/respond message,
    `edited_args` substitutes the tool arguments for `edit`).

        Attributes:
            client_message_id (Union[None, Unset, str]): Your idempotency key for this message, unique within the
                conversation. A retry with the same key returns the first outcome instead of a second turn.
            content (Union[Unset, str]):  Default: ''.
            decision (Union[MessageInDecisionType0, None, Unset]):
            edited_args (Union['MessageInEditedArgsType0', None, Unset]):
    """

    client_message_id: Union[None, Unset, str] = UNSET
    content: Union[Unset, str] = ""
    decision: Union[MessageInDecisionType0, None, Unset] = UNSET
    edited_args: Union["MessageInEditedArgsType0", None, Unset] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.message_in_edited_args_type_0 import MessageInEditedArgsType0

        client_message_id: Union[None, Unset, str]
        if isinstance(self.client_message_id, Unset):
            client_message_id = UNSET
        else:
            client_message_id = self.client_message_id

        content = self.content

        decision: Union[None, Unset, str]
        if isinstance(self.decision, Unset):
            decision = UNSET
        elif isinstance(self.decision, MessageInDecisionType0):
            decision = self.decision.value
        else:
            decision = self.decision

        edited_args: Union[None, Unset, dict[str, Any]]
        if isinstance(self.edited_args, Unset):
            edited_args = UNSET
        elif isinstance(self.edited_args, MessageInEditedArgsType0):
            edited_args = self.edited_args.to_dict()
        else:
            edited_args = self.edited_args

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if client_message_id is not UNSET:
            field_dict["client_message_id"] = client_message_id
        if content is not UNSET:
            field_dict["content"] = content
        if decision is not UNSET:
            field_dict["decision"] = decision
        if edited_args is not UNSET:
            field_dict["edited_args"] = edited_args

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.message_in_edited_args_type_0 import MessageInEditedArgsType0

        d = dict(src_dict)

        def _parse_client_message_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        client_message_id = _parse_client_message_id(d.pop("client_message_id", UNSET))

        content = d.pop("content", UNSET)

        def _parse_decision(data: object) -> Union[MessageInDecisionType0, None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                decision_type_0 = MessageInDecisionType0(data)

                return decision_type_0
            except:  # noqa: E722
                pass
            return cast(Union[MessageInDecisionType0, None, Unset], data)

        decision = _parse_decision(d.pop("decision", UNSET))

        def _parse_edited_args(data: object) -> Union["MessageInEditedArgsType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                edited_args_type_0 = MessageInEditedArgsType0.from_dict(data)

                return edited_args_type_0
            except:  # noqa: E722
                pass
            return cast(Union["MessageInEditedArgsType0", None, Unset], data)

        edited_args = _parse_edited_args(d.pop("edited_args", UNSET))

        message_in = cls(
            client_message_id=client_message_id,
            content=content,
            decision=decision,
            edited_args=edited_args,
        )

        message_in.additional_properties = d
        return message_in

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
