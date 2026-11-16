from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.studio_run_group_item_kind import StudioRunGroupItemKind
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.studio_conversation_group_out import StudioConversationGroupOut
    from ..models.studio_run_out import StudioRunOut


T = TypeVar("T", bound="StudioRunGroupItem")


@_attrs_define
class StudioRunGroupItem:
    """One row of `GET /api/runs/grouped`: a run that belongs to no
    conversation (`kind = "run"`, `run` set) or a whole conversation
    (`kind = "conversation"`, `conversation` set).

        Attributes:
            kind (StudioRunGroupItemKind):
            conversation (Union['StudioConversationGroupOut', None, Unset]):
            run (Union['StudioRunOut', None, Unset]):
    """

    kind: StudioRunGroupItemKind
    conversation: Union["StudioConversationGroupOut", None, Unset] = UNSET
    run: Union["StudioRunOut", None, Unset] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.studio_conversation_group_out import StudioConversationGroupOut
        from ..models.studio_run_out import StudioRunOut

        kind = self.kind.value

        conversation: Union[None, Unset, dict[str, Any]]
        if isinstance(self.conversation, Unset):
            conversation = UNSET
        elif isinstance(self.conversation, StudioConversationGroupOut):
            conversation = self.conversation.to_dict()
        else:
            conversation = self.conversation

        run: Union[None, Unset, dict[str, Any]]
        if isinstance(self.run, Unset):
            run = UNSET
        elif isinstance(self.run, StudioRunOut):
            run = self.run.to_dict()
        else:
            run = self.run

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "kind": kind,
            }
        )
        if conversation is not UNSET:
            field_dict["conversation"] = conversation
        if run is not UNSET:
            field_dict["run"] = run

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.studio_conversation_group_out import StudioConversationGroupOut
        from ..models.studio_run_out import StudioRunOut

        d = dict(src_dict)
        kind = StudioRunGroupItemKind(d.pop("kind"))

        def _parse_conversation(data: object) -> Union["StudioConversationGroupOut", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                conversation_type_0 = StudioConversationGroupOut.from_dict(data)

                return conversation_type_0
            except:  # noqa: E722
                pass
            return cast(Union["StudioConversationGroupOut", None, Unset], data)

        conversation = _parse_conversation(d.pop("conversation", UNSET))

        def _parse_run(data: object) -> Union["StudioRunOut", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                run_type_0 = StudioRunOut.from_dict(data)

                return run_type_0
            except:  # noqa: E722
                pass
            return cast(Union["StudioRunOut", None, Unset], data)

        run = _parse_run(d.pop("run", UNSET))

        studio_run_group_item = cls(
            kind=kind,
            conversation=conversation,
            run=run,
        )

        studio_run_group_item.additional_properties = d
        return studio_run_group_item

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
