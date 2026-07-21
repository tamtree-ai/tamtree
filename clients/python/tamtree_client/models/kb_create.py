from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.kb_create_retriever_filters import KbCreateRetrieverFilters


T = TypeVar("T", bound="KbCreate")


@_attrs_define
class KbCreate:
    """
    Attributes:
        name (str):
        chunk_overlap_pct (Union[Unset, int]):  Default: 15.
        chunk_target_tokens (Union[Unset, int]):  Default: 800.
        description (Union[Unset, str]):  Default: ''.
        embed_profile (Union[Unset, str]):  Default: ''.
        retriever_filters (Union[Unset, KbCreateRetrieverFilters]):
        retriever_min_score (Union[None, Unset, float]):
        retriever_mode (Union[Unset, str]):  Default: 'hybrid'.
        retriever_top_k (Union[Unset, int]):  Default: 5.
        vector_store (Union[Unset, str]):  Default: 'pgvector'.
    """

    name: str
    chunk_overlap_pct: Union[Unset, int] = 15
    chunk_target_tokens: Union[Unset, int] = 800
    description: Union[Unset, str] = ""
    embed_profile: Union[Unset, str] = ""
    retriever_filters: Union[Unset, "KbCreateRetrieverFilters"] = UNSET
    retriever_min_score: Union[None, Unset, float] = UNSET
    retriever_mode: Union[Unset, str] = "hybrid"
    retriever_top_k: Union[Unset, int] = 5
    vector_store: Union[Unset, str] = "pgvector"
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        chunk_overlap_pct = self.chunk_overlap_pct

        chunk_target_tokens = self.chunk_target_tokens

        description = self.description

        embed_profile = self.embed_profile

        retriever_filters: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.retriever_filters, Unset):
            retriever_filters = self.retriever_filters.to_dict()

        retriever_min_score: Union[None, Unset, float]
        if isinstance(self.retriever_min_score, Unset):
            retriever_min_score = UNSET
        else:
            retriever_min_score = self.retriever_min_score

        retriever_mode = self.retriever_mode

        retriever_top_k = self.retriever_top_k

        vector_store = self.vector_store

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "name": name,
            }
        )
        if chunk_overlap_pct is not UNSET:
            field_dict["chunk_overlap_pct"] = chunk_overlap_pct
        if chunk_target_tokens is not UNSET:
            field_dict["chunk_target_tokens"] = chunk_target_tokens
        if description is not UNSET:
            field_dict["description"] = description
        if embed_profile is not UNSET:
            field_dict["embed_profile"] = embed_profile
        if retriever_filters is not UNSET:
            field_dict["retriever_filters"] = retriever_filters
        if retriever_min_score is not UNSET:
            field_dict["retriever_min_score"] = retriever_min_score
        if retriever_mode is not UNSET:
            field_dict["retriever_mode"] = retriever_mode
        if retriever_top_k is not UNSET:
            field_dict["retriever_top_k"] = retriever_top_k
        if vector_store is not UNSET:
            field_dict["vector_store"] = vector_store

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.kb_create_retriever_filters import KbCreateRetrieverFilters

        d = dict(src_dict)
        name = d.pop("name")

        chunk_overlap_pct = d.pop("chunk_overlap_pct", UNSET)

        chunk_target_tokens = d.pop("chunk_target_tokens", UNSET)

        description = d.pop("description", UNSET)

        embed_profile = d.pop("embed_profile", UNSET)

        _retriever_filters = d.pop("retriever_filters", UNSET)
        retriever_filters: Union[Unset, KbCreateRetrieverFilters]
        if isinstance(_retriever_filters, Unset):
            retriever_filters = UNSET
        else:
            retriever_filters = KbCreateRetrieverFilters.from_dict(_retriever_filters)

        def _parse_retriever_min_score(data: object) -> Union[None, Unset, float]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, float], data)

        retriever_min_score = _parse_retriever_min_score(d.pop("retriever_min_score", UNSET))

        retriever_mode = d.pop("retriever_mode", UNSET)

        retriever_top_k = d.pop("retriever_top_k", UNSET)

        vector_store = d.pop("vector_store", UNSET)

        kb_create = cls(
            name=name,
            chunk_overlap_pct=chunk_overlap_pct,
            chunk_target_tokens=chunk_target_tokens,
            description=description,
            embed_profile=embed_profile,
            retriever_filters=retriever_filters,
            retriever_min_score=retriever_min_score,
            retriever_mode=retriever_mode,
            retriever_top_k=retriever_top_k,
            vector_store=vector_store,
        )

        kb_create.additional_properties = d
        return kb_create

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
