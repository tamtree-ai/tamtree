import datetime
from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

T = TypeVar("T", bound="DocumentOut")


@_attrs_define
class DocumentOut:
    """
    Attributes:
        chunk_count (int):
        created_at (datetime.datetime):
        error (str):
        id (str):
        kb_id (str):
        mime_type (str):
        source_kind (str):
        status (str):
        updated_at (datetime.datetime):
        uri (str):
    """

    chunk_count: int
    created_at: datetime.datetime
    error: str
    id: str
    kb_id: str
    mime_type: str
    source_kind: str
    status: str
    updated_at: datetime.datetime
    uri: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        chunk_count = self.chunk_count

        created_at = self.created_at.isoformat()

        error = self.error

        id = self.id

        kb_id = self.kb_id

        mime_type = self.mime_type

        source_kind = self.source_kind

        status = self.status

        updated_at = self.updated_at.isoformat()

        uri = self.uri

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "chunk_count": chunk_count,
                "created_at": created_at,
                "error": error,
                "id": id,
                "kb_id": kb_id,
                "mime_type": mime_type,
                "source_kind": source_kind,
                "status": status,
                "updated_at": updated_at,
                "uri": uri,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        chunk_count = d.pop("chunk_count")

        created_at = isoparse(d.pop("created_at"))

        error = d.pop("error")

        id = d.pop("id")

        kb_id = d.pop("kb_id")

        mime_type = d.pop("mime_type")

        source_kind = d.pop("source_kind")

        status = d.pop("status")

        updated_at = isoparse(d.pop("updated_at"))

        uri = d.pop("uri")

        document_out = cls(
            chunk_count=chunk_count,
            created_at=created_at,
            error=error,
            id=id,
            kb_id=kb_id,
            mime_type=mime_type,
            source_kind=source_kind,
            status=status,
            updated_at=updated_at,
            uri=uri,
        )

        document_out.additional_properties = d
        return document_out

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
