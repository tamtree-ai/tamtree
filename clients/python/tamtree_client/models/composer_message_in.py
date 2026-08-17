from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.composer_chat_turn import ComposerChatTurn
    from ..models.flow_definition import FlowDefinition


T = TypeVar("T", bound="ComposerMessageIn")


@_attrs_define
class ComposerMessageIn:
    """One composer message plus the editor state it was sent against.

    `definition` is the client's *draft* as it stands, parsed but deliberately
    not `validate_flow`'d: a draft mid-edit legitimately carries advisory gaps
    (an unconnected credential, a param the user has not filled in yet), and
    refusing to compose against one would make the panel useless exactly when
    it is most wanted. The structural rules are enforced per edit by
    `ComposerDraft` on the worker instead.

    **Context (B3).** `context_node_ids` names the steps this turn is about —
    what the panel's chips say out loud. `selected_node_id` is the one-node
    shorthand that predates it and is kept because a generated client already
    ships it; `context()` normalizes the two into one list before anything
    downstream reads them, so the worker only ever sees a single concept.

        Attributes:
            content (str):
            definition (FlowDefinition):
            context_node_ids (Union[Unset, list[str]]):
            messages (Union[Unset, list['ComposerChatTurn']]):
            model_profile_id (Union[None, Unset, str]):
            selected_node_id (Union[None, Unset, str]):
    """

    content: str
    definition: "FlowDefinition"
    context_node_ids: Union[Unset, list[str]] = UNSET
    messages: Union[Unset, list["ComposerChatTurn"]] = UNSET
    model_profile_id: Union[None, Unset, str] = UNSET
    selected_node_id: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        content = self.content

        definition = self.definition.to_dict()

        context_node_ids: Union[Unset, list[str]] = UNSET
        if not isinstance(self.context_node_ids, Unset):
            context_node_ids = self.context_node_ids

        messages: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.messages, Unset):
            messages = []
            for messages_item_data in self.messages:
                messages_item = messages_item_data.to_dict()
                messages.append(messages_item)

        model_profile_id: Union[None, Unset, str]
        if isinstance(self.model_profile_id, Unset):
            model_profile_id = UNSET
        else:
            model_profile_id = self.model_profile_id

        selected_node_id: Union[None, Unset, str]
        if isinstance(self.selected_node_id, Unset):
            selected_node_id = UNSET
        else:
            selected_node_id = self.selected_node_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "content": content,
                "definition": definition,
            }
        )
        if context_node_ids is not UNSET:
            field_dict["context_node_ids"] = context_node_ids
        if messages is not UNSET:
            field_dict["messages"] = messages
        if model_profile_id is not UNSET:
            field_dict["model_profile_id"] = model_profile_id
        if selected_node_id is not UNSET:
            field_dict["selected_node_id"] = selected_node_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.composer_chat_turn import ComposerChatTurn
        from ..models.flow_definition import FlowDefinition

        d = dict(src_dict)
        content = d.pop("content")

        definition = FlowDefinition.from_dict(d.pop("definition"))

        context_node_ids = cast(list[str], d.pop("context_node_ids", UNSET))

        messages = []
        _messages = d.pop("messages", UNSET)
        for messages_item_data in _messages or []:
            messages_item = ComposerChatTurn.from_dict(messages_item_data)

            messages.append(messages_item)

        def _parse_model_profile_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        model_profile_id = _parse_model_profile_id(d.pop("model_profile_id", UNSET))

        def _parse_selected_node_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        selected_node_id = _parse_selected_node_id(d.pop("selected_node_id", UNSET))

        composer_message_in = cls(
            content=content,
            definition=definition,
            context_node_ids=context_node_ids,
            messages=messages,
            model_profile_id=model_profile_id,
            selected_node_id=selected_node_id,
        )

        composer_message_in.additional_properties = d
        return composer_message_in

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
