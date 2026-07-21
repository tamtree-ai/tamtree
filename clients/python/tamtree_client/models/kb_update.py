from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.kb_update_retriever_filters_type_0 import KbUpdateRetrieverFiltersType0


T = TypeVar("T", bound="KbUpdate")


@_attrs_define
class KbUpdate:
    """
    Attributes:
        chunk_overlap_pct (Union[None, Unset, int]):
        chunk_target_tokens (Union[None, Unset, int]):
        description (Union[None, Unset, str]):
        embed_profile (Union[None, Unset, str]):
        name (Union[None, Unset, str]):
        retriever_filters (Union['KbUpdateRetrieverFiltersType0', None, Unset]):
        retriever_min_score (Union[None, Unset, float]):
        retriever_mode (Union[None, Unset, str]):
        retriever_top_k (Union[None, Unset, int]):
        vector_store (Union[None, Unset, str]):
    """

    chunk_overlap_pct: Union[None, Unset, int] = UNSET
    chunk_target_tokens: Union[None, Unset, int] = UNSET
    description: Union[None, Unset, str] = UNSET
    embed_profile: Union[None, Unset, str] = UNSET
    name: Union[None, Unset, str] = UNSET
    retriever_filters: Union["KbUpdateRetrieverFiltersType0", None, Unset] = UNSET
    retriever_min_score: Union[None, Unset, float] = UNSET
    retriever_mode: Union[None, Unset, str] = UNSET
    retriever_top_k: Union[None, Unset, int] = UNSET
    vector_store: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.kb_update_retriever_filters_type_0 import KbUpdateRetrieverFiltersType0

        chunk_overlap_pct: Union[None, Unset, int]
        if isinstance(self.chunk_overlap_pct, Unset):
            chunk_overlap_pct = UNSET
        else:
            chunk_overlap_pct = self.chunk_overlap_pct

        chunk_target_tokens: Union[None, Unset, int]
        if isinstance(self.chunk_target_tokens, Unset):
            chunk_target_tokens = UNSET
        else:
            chunk_target_tokens = self.chunk_target_tokens

        description: Union[None, Unset, str]
        if isinstance(self.description, Unset):
            description = UNSET
        else:
            description = self.description

        embed_profile: Union[None, Unset, str]
        if isinstance(self.embed_profile, Unset):
            embed_profile = UNSET
        else:
            embed_profile = self.embed_profile

        name: Union[None, Unset, str]
        if isinstance(self.name, Unset):
            name = UNSET
        else:
            name = self.name

        retriever_filters: Union[None, Unset, dict[str, Any]]
        if isinstance(self.retriever_filters, Unset):
            retriever_filters = UNSET
        elif isinstance(self.retriever_filters, KbUpdateRetrieverFiltersType0):
            retriever_filters = self.retriever_filters.to_dict()
        else:
            retriever_filters = self.retriever_filters

        retriever_min_score: Union[None, Unset, float]
        if isinstance(self.retriever_min_score, Unset):
            retriever_min_score = UNSET
        else:
            retriever_min_score = self.retriever_min_score

        retriever_mode: Union[None, Unset, str]
        if isinstance(self.retriever_mode, Unset):
            retriever_mode = UNSET
        else:
            retriever_mode = self.retriever_mode

        retriever_top_k: Union[None, Unset, int]
        if isinstance(self.retriever_top_k, Unset):
            retriever_top_k = UNSET
        else:
            retriever_top_k = self.retriever_top_k

        vector_store: Union[None, Unset, str]
        if isinstance(self.vector_store, Unset):
            vector_store = UNSET
        else:
            vector_store = self.vector_store

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if chunk_overlap_pct is not UNSET:
            field_dict["chunk_overlap_pct"] = chunk_overlap_pct
        if chunk_target_tokens is not UNSET:
            field_dict["chunk_target_tokens"] = chunk_target_tokens
        if description is not UNSET:
            field_dict["description"] = description
        if embed_profile is not UNSET:
            field_dict["embed_profile"] = embed_profile
        if name is not UNSET:
            field_dict["name"] = name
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
        from ..models.kb_update_retriever_filters_type_0 import KbUpdateRetrieverFiltersType0

        d = dict(src_dict)

        def _parse_chunk_overlap_pct(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        chunk_overlap_pct = _parse_chunk_overlap_pct(d.pop("chunk_overlap_pct", UNSET))

        def _parse_chunk_target_tokens(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        chunk_target_tokens = _parse_chunk_target_tokens(d.pop("chunk_target_tokens", UNSET))

        def _parse_description(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        description = _parse_description(d.pop("description", UNSET))

        def _parse_embed_profile(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        embed_profile = _parse_embed_profile(d.pop("embed_profile", UNSET))

        def _parse_name(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        name = _parse_name(d.pop("name", UNSET))

        def _parse_retriever_filters(data: object) -> Union["KbUpdateRetrieverFiltersType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                retriever_filters_type_0 = KbUpdateRetrieverFiltersType0.from_dict(data)

                return retriever_filters_type_0
            except:  # noqa: E722
                pass
            return cast(Union["KbUpdateRetrieverFiltersType0", None, Unset], data)

        retriever_filters = _parse_retriever_filters(d.pop("retriever_filters", UNSET))

        def _parse_retriever_min_score(data: object) -> Union[None, Unset, float]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, float], data)

        retriever_min_score = _parse_retriever_min_score(d.pop("retriever_min_score", UNSET))

        def _parse_retriever_mode(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        retriever_mode = _parse_retriever_mode(d.pop("retriever_mode", UNSET))

        def _parse_retriever_top_k(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        retriever_top_k = _parse_retriever_top_k(d.pop("retriever_top_k", UNSET))

        def _parse_vector_store(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        vector_store = _parse_vector_store(d.pop("vector_store", UNSET))

        kb_update = cls(
            chunk_overlap_pct=chunk_overlap_pct,
            chunk_target_tokens=chunk_target_tokens,
            description=description,
            embed_profile=embed_profile,
            name=name,
            retriever_filters=retriever_filters,
            retriever_min_score=retriever_min_score,
            retriever_mode=retriever_mode,
            retriever_top_k=retriever_top_k,
            vector_store=vector_store,
        )

        kb_update.additional_properties = d
        return kb_update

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
