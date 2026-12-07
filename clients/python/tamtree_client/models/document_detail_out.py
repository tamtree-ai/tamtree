import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.document_detail_out_source import DocumentDetailOutSource
    from ..models.document_progress import DocumentProgress


T = TypeVar("T", bound="DocumentDetailOut")


@_attrs_define
class DocumentDetailOut:
    """Knowledge indexing 4.3: one document for the document drawer — the row,
    plus what it was read from and which metadata keys its passages carry.

        Attributes:
            chunk_count (int):
            created_at (datetime.datetime):
            error (str):
            id (str):
            ingest_stage (str):
            kb_id (str):
            metadata_keys (list[str]):
            mime_type (str):
            parent_document_id (Union[None, str]):
            run_id (Union[None, str]):
            source (DocumentDetailOutSource):
            source_kind (str):
            source_version (Union[None, int]):
            status (str):
            tags (list[str]):
            title (str):
            updated_at (datetime.datetime):
            uri (str):
            warning (str):
            asset_id (Union[None, Unset, str]):
            progress (Union[Unset, DocumentProgress]): Knowledge indexing 4.2: how far a document's ingest has got, for
                Studio's
                "1,200 / 3,400 passages" and "started 2 min ago". Best-effort, reported by
                the pipeline as it runs; each field is absent until it has been reported.
            searchable_after_rebuild (Union[Unset, bool]):  Default: False.
    """

    chunk_count: int
    created_at: datetime.datetime
    error: str
    id: str
    ingest_stage: str
    kb_id: str
    metadata_keys: list[str]
    mime_type: str
    parent_document_id: Union[None, str]
    run_id: Union[None, str]
    source: "DocumentDetailOutSource"
    source_kind: str
    source_version: Union[None, int]
    status: str
    tags: list[str]
    title: str
    updated_at: datetime.datetime
    uri: str
    warning: str
    asset_id: Union[None, Unset, str] = UNSET
    progress: Union[Unset, "DocumentProgress"] = UNSET
    searchable_after_rebuild: Union[Unset, bool] = False
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        chunk_count = self.chunk_count

        created_at = self.created_at.isoformat()

        error = self.error

        id = self.id

        ingest_stage = self.ingest_stage

        kb_id = self.kb_id

        metadata_keys = self.metadata_keys

        mime_type = self.mime_type

        parent_document_id: Union[None, str]
        parent_document_id = self.parent_document_id

        run_id: Union[None, str]
        run_id = self.run_id

        source = self.source.to_dict()

        source_kind = self.source_kind

        source_version: Union[None, int]
        source_version = self.source_version

        status = self.status

        tags = self.tags

        title = self.title

        updated_at = self.updated_at.isoformat()

        uri = self.uri

        warning = self.warning

        asset_id: Union[None, Unset, str]
        if isinstance(self.asset_id, Unset):
            asset_id = UNSET
        else:
            asset_id = self.asset_id

        progress: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.progress, Unset):
            progress = self.progress.to_dict()

        searchable_after_rebuild = self.searchable_after_rebuild

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "chunk_count": chunk_count,
                "created_at": created_at,
                "error": error,
                "id": id,
                "ingest_stage": ingest_stage,
                "kb_id": kb_id,
                "metadata_keys": metadata_keys,
                "mime_type": mime_type,
                "parent_document_id": parent_document_id,
                "run_id": run_id,
                "source": source,
                "source_kind": source_kind,
                "source_version": source_version,
                "status": status,
                "tags": tags,
                "title": title,
                "updated_at": updated_at,
                "uri": uri,
                "warning": warning,
            }
        )
        if asset_id is not UNSET:
            field_dict["asset_id"] = asset_id
        if progress is not UNSET:
            field_dict["progress"] = progress
        if searchable_after_rebuild is not UNSET:
            field_dict["searchable_after_rebuild"] = searchable_after_rebuild

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.document_detail_out_source import DocumentDetailOutSource
        from ..models.document_progress import DocumentProgress

        d = dict(src_dict)
        chunk_count = d.pop("chunk_count")

        created_at = isoparse(d.pop("created_at"))

        error = d.pop("error")

        id = d.pop("id")

        ingest_stage = d.pop("ingest_stage")

        kb_id = d.pop("kb_id")

        metadata_keys = cast(list[str], d.pop("metadata_keys"))

        mime_type = d.pop("mime_type")

        def _parse_parent_document_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        parent_document_id = _parse_parent_document_id(d.pop("parent_document_id"))

        def _parse_run_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        run_id = _parse_run_id(d.pop("run_id"))

        source = DocumentDetailOutSource.from_dict(d.pop("source"))

        source_kind = d.pop("source_kind")

        def _parse_source_version(data: object) -> Union[None, int]:
            if data is None:
                return data
            return cast(Union[None, int], data)

        source_version = _parse_source_version(d.pop("source_version"))

        status = d.pop("status")

        tags = cast(list[str], d.pop("tags"))

        title = d.pop("title")

        updated_at = isoparse(d.pop("updated_at"))

        uri = d.pop("uri")

        warning = d.pop("warning")

        def _parse_asset_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        asset_id = _parse_asset_id(d.pop("asset_id", UNSET))

        _progress = d.pop("progress", UNSET)
        progress: Union[Unset, DocumentProgress]
        if isinstance(_progress, Unset):
            progress = UNSET
        else:
            progress = DocumentProgress.from_dict(_progress)

        searchable_after_rebuild = d.pop("searchable_after_rebuild", UNSET)

        document_detail_out = cls(
            chunk_count=chunk_count,
            created_at=created_at,
            error=error,
            id=id,
            ingest_stage=ingest_stage,
            kb_id=kb_id,
            metadata_keys=metadata_keys,
            mime_type=mime_type,
            parent_document_id=parent_document_id,
            run_id=run_id,
            source=source,
            source_kind=source_kind,
            source_version=source_version,
            status=status,
            tags=tags,
            title=title,
            updated_at=updated_at,
            uri=uri,
            warning=warning,
            asset_id=asset_id,
            progress=progress,
            searchable_after_rebuild=searchable_after_rebuild,
        )

        document_detail_out.additional_properties = d
        return document_detail_out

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
