from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.document_create_source_kind import DocumentCreateSourceKind
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.field_map_in import FieldMapIn


T = TypeVar("T", bound="DocumentCreate")


@_attrs_define
class DocumentCreate:
    """
    Attributes:
        source_kind (DocumentCreateSourceKind):
        content_base64 (Union[None, Unset, str]):
        field_map (Union['FieldMapIn', None, Unset]):
        filename (Union[Unset, str]):  Default: ''.
        mime_type (Union[Unset, str]):  Default: 'text/plain'.
        tags (Union[Unset, list[str]]):
        text (Union[None, Unset, str]):
        title (Union[Unset, str]):  Default: ''.
        url (Union[None, Unset, str]):
    """

    source_kind: DocumentCreateSourceKind
    content_base64: Union[None, Unset, str] = UNSET
    field_map: Union["FieldMapIn", None, Unset] = UNSET
    filename: Union[Unset, str] = ""
    mime_type: Union[Unset, str] = "text/plain"
    tags: Union[Unset, list[str]] = UNSET
    text: Union[None, Unset, str] = UNSET
    title: Union[Unset, str] = ""
    url: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.field_map_in import FieldMapIn

        source_kind = self.source_kind.value

        content_base64: Union[None, Unset, str]
        if isinstance(self.content_base64, Unset):
            content_base64 = UNSET
        else:
            content_base64 = self.content_base64

        field_map: Union[None, Unset, dict[str, Any]]
        if isinstance(self.field_map, Unset):
            field_map = UNSET
        elif isinstance(self.field_map, FieldMapIn):
            field_map = self.field_map.to_dict()
        else:
            field_map = self.field_map

        filename = self.filename

        mime_type = self.mime_type

        tags: Union[Unset, list[str]] = UNSET
        if not isinstance(self.tags, Unset):
            tags = self.tags

        text: Union[None, Unset, str]
        if isinstance(self.text, Unset):
            text = UNSET
        else:
            text = self.text

        title = self.title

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
        if field_map is not UNSET:
            field_dict["field_map"] = field_map
        if filename is not UNSET:
            field_dict["filename"] = filename
        if mime_type is not UNSET:
            field_dict["mime_type"] = mime_type
        if tags is not UNSET:
            field_dict["tags"] = tags
        if text is not UNSET:
            field_dict["text"] = text
        if title is not UNSET:
            field_dict["title"] = title
        if url is not UNSET:
            field_dict["url"] = url

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.field_map_in import FieldMapIn

        d = dict(src_dict)
        source_kind = DocumentCreateSourceKind(d.pop("source_kind"))

        def _parse_content_base64(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        content_base64 = _parse_content_base64(d.pop("content_base64", UNSET))

        def _parse_field_map(data: object) -> Union["FieldMapIn", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                field_map_type_0 = FieldMapIn.from_dict(data)

                return field_map_type_0
            except:  # noqa: E722
                pass
            return cast(Union["FieldMapIn", None, Unset], data)

        field_map = _parse_field_map(d.pop("field_map", UNSET))

        filename = d.pop("filename", UNSET)

        mime_type = d.pop("mime_type", UNSET)

        tags = cast(list[str], d.pop("tags", UNSET))

        def _parse_text(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        text = _parse_text(d.pop("text", UNSET))

        title = d.pop("title", UNSET)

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
            field_map=field_map,
            filename=filename,
            mime_type=mime_type,
            tags=tags,
            text=text,
            title=title,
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
