from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.document_create_source_kind import DocumentCreateSourceKind
from ..types import UNSET, Unset

T = TypeVar("T", bound="DocumentCreate")


@_attrs_define
class DocumentCreate:
    """
    Attributes:
        source_kind (DocumentCreateSourceKind):
        content_base64 (Union[None, Unset, str]):
        filename (Union[Unset, str]):  Default: ''.
        mime_type (Union[Unset, str]):  Default: 'text/plain'.
        text (Union[None, Unset, str]):
        url (Union[None, Unset, str]):
    """

    source_kind: DocumentCreateSourceKind
    content_base64: Union[None, Unset, str] = UNSET
    filename: Union[Unset, str] = ""
    mime_type: Union[Unset, str] = "text/plain"
    text: Union[None, Unset, str] = UNSET
    url: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        source_kind = self.source_kind.value

        content_base64: Union[None, Unset, str]
        if isinstance(self.content_base64, Unset):
            content_base64 = UNSET
        else:
            content_base64 = self.content_base64

        filename = self.filename

        mime_type = self.mime_type

        text: Union[None, Unset, str]
        if isinstance(self.text, Unset):
            text = UNSET
        else:
            text = self.text

        url: Union[None, Unset, str]
        if isinstance(self.url, Unset):
            url = UNSET
        else:
            url = self.url

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "source_kind": source_kind,
            }
        )
        if content_base64 is not UNSET:
            field_dict["content_base64"] = content_base64
        if filename is not UNSET:
            field_dict["filename"] = filename
        if mime_type is not UNSET:
            field_dict["mime_type"] = mime_type
        if text is not UNSET:
            field_dict["text"] = text
        if url is not UNSET:
            field_dict["url"] = url

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        source_kind = DocumentCreateSourceKind(d.pop("source_kind"))

        def _parse_content_base64(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        content_base64 = _parse_content_base64(d.pop("content_base64", UNSET))

        filename = d.pop("filename", UNSET)

        mime_type = d.pop("mime_type", UNSET)

        def _parse_text(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        text = _parse_text(d.pop("text", UNSET))

        def _parse_url(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        url = _parse_url(d.pop("url", UNSET))

        document_create = cls(
            source_kind=source_kind,
            content_base64=content_base64,
            filename=filename,
            mime_type=mime_type,
            text=text,
            url=url,
        )

        document_create.additional_properties = d
        return document_create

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
