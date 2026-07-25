from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="AttachmentRef")


@_attrs_define
class AttachmentRef:
    """P8.7 (WS6): a stored upload the chat harness turns into model input.
    Refs-not-payloads (§6.2) — only this small descriptor rides Temporal
    history and the `human_input` signal; the bytes stay in the object store
    under `key`, fetched activity-side by the harness at segment build. The
    content type is validated against the server-side allowlist before a ref
    is ever minted, so the harness trusts it to pick the model-input shape.

        Attributes:
            content_type (str):
            id (str):
            key (str):
            name (str):
            size (int):
    """

    content_type: str
    id: str
    key: str
    name: str
    size: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        content_type = self.content_type

        id = self.id

        key = self.key

        name = self.name

        size = self.size

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "content_type": content_type,
                "id": id,
                "key": key,
                "name": name,
                "size": size,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        content_type = d.pop("content_type")

        id = d.pop("id")

        key = d.pop("key")

        name = d.pop("name")

        size = d.pop("size")

        attachment_ref = cls(
            content_type=content_type,
            id=id,
            key=key,
            name=name,
            size=size,
        )

        attachment_ref.additional_properties = d
        return attachment_ref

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
