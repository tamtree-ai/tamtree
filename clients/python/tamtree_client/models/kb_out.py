import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

if TYPE_CHECKING:
    from ..models.kb_out_retriever_filters import KbOutRetrieverFilters


T = TypeVar("T", bound="KbOut")


@_attrs_define
class KbOut:
    """
    Attributes:
        chunk_count (int):
        chunk_overlap_pct (int):
        chunk_target_tokens (int):
        created_at (datetime.datetime):
        description (str):
        document_count (int):
        embed_dim (int):
        embed_profile (str):
        id (str):
        name (str):
        retriever_filters (KbOutRetrieverFilters):
        retriever_min_score (Union[None, float]):
        retriever_mode (str):
        retriever_top_k (int):
        updated_at (datetime.datetime):
        vector_store (str):
    """

    chunk_count: int
    chunk_overlap_pct: int
    chunk_target_tokens: int
    created_at: datetime.datetime
    description: str
    document_count: int
    embed_dim: int
    embed_profile: str
    id: str
    name: str
    retriever_filters: "KbOutRetrieverFilters"
    retriever_min_score: Union[None, float]
    retriever_mode: str
    retriever_top_k: int
    updated_at: datetime.datetime
    vector_store: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        chunk_count = self.chunk_count

        chunk_overlap_pct = self.chunk_overlap_pct

        chunk_target_tokens = self.chunk_target_tokens

        created_at = self.created_at.isoformat()

        description = self.description

        document_count = self.document_count

        embed_dim = self.embed_dim

        embed_profile = self.embed_profile

        id = self.id

        name = self.name

        retriever_filters = self.retriever_filters.to_dict()

        retriever_min_score: Union[None, float]
        retriever_min_score = self.retriever_min_score

        retriever_mode = self.retriever_mode

        retriever_top_k = self.retriever_top_k

        updated_at = self.updated_at.isoformat()

        vector_store = self.vector_store

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "chunk_count": chunk_count,
                "chunk_overlap_pct": chunk_overlap_pct,
                "chunk_target_tokens": chunk_target_tokens,
                "created_at": created_at,
                "description": description,
                "document_count": document_count,
                "embed_dim": embed_dim,
                "embed_profile": embed_profile,
                "id": id,
                "name": name,
                "retriever_filters": retriever_filters,
                "retriever_min_score": retriever_min_score,
                "retriever_mode": retriever_mode,
                "retriever_top_k": retriever_top_k,
                "updated_at": updated_at,
                "vector_store": vector_store,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.kb_out_retriever_filters import KbOutRetrieverFilters

        d = dict(src_dict)
        chunk_count = d.pop("chunk_count")

        chunk_overlap_pct = d.pop("chunk_overlap_pct")

        chunk_target_tokens = d.pop("chunk_target_tokens")

        created_at = isoparse(d.pop("created_at"))

        description = d.pop("description")

        document_count = d.pop("document_count")

        embed_dim = d.pop("embed_dim")

        embed_profile = d.pop("embed_profile")

        id = d.pop("id")

        name = d.pop("name")

        retriever_filters = KbOutRetrieverFilters.from_dict(d.pop("retriever_filters"))

        def _parse_retriever_min_score(data: object) -> Union[None, float]:
            if data is None:
                return data
            return cast(Union[None, float], data)

        retriever_min_score = _parse_retriever_min_score(d.pop("retriever_min_score"))

        retriever_mode = d.pop("retriever_mode")

        retriever_top_k = d.pop("retriever_top_k")

        updated_at = isoparse(d.pop("updated_at"))

        vector_store = d.pop("vector_store")

        kb_out = cls(
            chunk_count=chunk_count,
            chunk_overlap_pct=chunk_overlap_pct,
            chunk_target_tokens=chunk_target_tokens,
            created_at=created_at,
            description=description,
            document_count=document_count,
            embed_dim=embed_dim,
            embed_profile=embed_profile,
            id=id,
            name=name,
            retriever_filters=retriever_filters,
            retriever_min_score=retriever_min_score,
            retriever_mode=retriever_mode,
            retriever_top_k=retriever_top_k,
            updated_at=updated_at,
            vector_store=vector_store,
        )

        kb_out.additional_properties = d
        return kb_out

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
