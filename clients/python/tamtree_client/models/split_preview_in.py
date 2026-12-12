from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="SplitPreviewIn")


@_attrs_define
class SplitPreviewIn:
    """4.4: what to split, and how. A document of the KB whose original is
    kept (an upload), or a sample sent with the request. Settings left out are
    the KB's own, so an untouched preview shows what the next ingest does.

        Attributes:
            chunk_overlap_pct (Union[None, Unset, int]):
            chunk_strategy (Union[None, Unset, str]):
            chunk_target_tokens (Union[None, Unset, int]):
            content_base64 (Union[None, Unset, str]):
            document_id (Union[None, Unset, str]):
            filename (Union[Unset, str]):  Default: ''.
            mime_type (Union[Unset, str]):  Default: 'text/plain'.
            text (Union[None, Unset, str]):
    """

    chunk_overlap_pct: Union[None, Unset, int] = UNSET
    chunk_strategy: Union[None, Unset, str] = UNSET
    chunk_target_tokens: Union[None, Unset, int] = UNSET
    content_base64: Union[None, Unset, str] = UNSET
    document_id: Union[None, Unset, str] = UNSET
    filename: Union[Unset, str] = ""
    mime_type: Union[Unset, str] = "text/plain"
    text: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        chunk_overlap_pct: Union[None, Unset, int]
        if isinstance(self.chunk_overlap_pct, Unset):
            chunk_overlap_pct = UNSET
        else:
            chunk_overlap_pct = self.chunk_overlap_pct

        chunk_strategy: Union[None, Unset, str]
        if isinstance(self.chunk_strategy, Unset):
            chunk_strategy = UNSET
        else:
            chunk_strategy = self.chunk_strategy

        chunk_target_tokens: Union[None, Unset, int]
        if isinstance(self.chunk_target_tokens, Unset):
            chunk_target_tokens = UNSET
        else:
            chunk_target_tokens = self.chunk_target_tokens

        content_base64: Union[None, Unset, str]
        if isinstance(self.content_base64, Unset):
            content_base64 = UNSET
        else:
            content_base64 = self.content_base64

        document_id: Union[None, Unset, str]
        if isinstance(self.document_id, Unset):
            document_id = UNSET
        else:
            document_id = self.document_id

        filename = self.filename

        mime_type = self.mime_type

        text: Union[None, Unset, str]
        if isinstance(self.text, Unset):
            text = UNSET
        else:
            text = self.text

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if chunk_overlap_pct is not UNSET:
            field_dict["chunk_overlap_pct"] = chunk_overlap_pct
        if chunk_strategy is not UNSET:
            field_dict["chunk_strategy"] = chunk_strategy
        if chunk_target_tokens is not UNSET:
            field_dict["chunk_target_tokens"] = chunk_target_tokens
        if content_base64 is not UNSET:
            field_dict["content_base64"] = content_base64
        if document_id is not UNSET:
            field_dict["document_id"] = document_id
        if filename is not UNSET:
            field_dict["filename"] = filename
        if mime_type is not UNSET:
            field_dict["mime_type"] = mime_type
        if text is not UNSET:
            field_dict["text"] = text

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)

        def _parse_chunk_overlap_pct(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        chunk_overlap_pct = _parse_chunk_overlap_pct(d.pop("chunk_overlap_pct", UNSET))

        def _parse_chunk_strategy(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        chunk_strategy = _parse_chunk_strategy(d.pop("chunk_strategy", UNSET))

        def _parse_chunk_target_tokens(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        chunk_target_tokens = _parse_chunk_target_tokens(d.pop("chunk_target_tokens", UNSET))

        def _parse_content_base64(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        content_base64 = _parse_content_base64(d.pop("content_base64", UNSET))

        def _parse_document_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        document_id = _parse_document_id(d.pop("document_id", UNSET))

        filename = d.pop("filename", UNSET)

        mime_type = d.pop("mime_type", UNSET)

        def _parse_text(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        text = _parse_text(d.pop("text", UNSET))

        split_preview_in = cls(
            chunk_overlap_pct=chunk_overlap_pct,
            chunk_strategy=chunk_strategy,
            chunk_target_tokens=chunk_target_tokens,
            content_base64=content_base64,
            document_id=document_id,
            filename=filename,
            mime_type=mime_type,
            text=text,
        )

        split_preview_in.additional_properties = d
        return split_preview_in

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
