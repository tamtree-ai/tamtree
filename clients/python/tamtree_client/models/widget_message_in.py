from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.attachment_ref import AttachmentRef


T = TypeVar("T", bound="WidgetMessageIn")


@_attrs_define
class WidgetMessageIn:
    """
    Attributes:
        conversation_id (str):
        attachments (Union[Unset, list['AttachmentRef']]):
        client_message_id (Union[None, Unset, str]):
        content (Union[Unset, str]):  Default: ''.
    """

    conversation_id: str
    attachments: Union[Unset, list["AttachmentRef"]] = UNSET
    client_message_id: Union[None, Unset, str] = UNSET
    content: Union[Unset, str] = ""
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        conversation_id = self.conversation_id

        attachments: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.attachments, Unset):
            attachments = []
            for attachments_item_data in self.attachments:
                attachments_item = attachments_item_data.to_dict()
                attachments.append(attachments_item)

        client_message_id: Union[None, Unset, str]
        if isinstance(self.client_message_id, Unset):
            client_message_id = UNSET
        else:
            client_message_id = self.client_message_id

        content = self.content

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "conversation_id": conversation_id,
            }
        )
        if attachments is not UNSET:
            field_dict["attachments"] = attachments
        if client_message_id is not UNSET:
            field_dict["client_message_id"] = client_message_id
        if content is not UNSET:
            field_dict["content"] = content

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.attachment_ref import AttachmentRef

        d = dict(src_dict)
        conversation_id = d.pop("conversation_id")

        attachments = []
        _attachments = d.pop("attachments", UNSET)
        for attachments_item_data in _attachments or []:
            attachments_item = AttachmentRef.from_dict(attachments_item_data)

            attachments.append(attachments_item)

        def _parse_client_message_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        client_message_id = _parse_client_message_id(d.pop("client_message_id", UNSET))

        content = d.pop("content", UNSET)

        widget_message_in = cls(
            conversation_id=conversation_id,
            attachments=attachments,
            client_message_id=client_message_id,
            content=content,
        )

        widget_message_in.additional_properties = d
        return widget_message_in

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
