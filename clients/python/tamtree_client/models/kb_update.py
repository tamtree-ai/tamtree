from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.kb_update_backing_type_0 import KbUpdateBackingType0
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.kb_pipeline import KbPipeline
    from ..models.kb_query_pipeline import KbQueryPipeline
    from ..models.kb_update_draft_type_0 import KbUpdateDraftType0
    from ..models.kb_update_provider_config_type_0 import KbUpdateProviderConfigType0
    from ..models.kb_update_retriever_filters_type_0 import KbUpdateRetrieverFiltersType0
    from ..models.prep_in import PrepIn


T = TypeVar("T", bound="KbUpdate")


@_attrs_define
class KbUpdate:
    """
    Attributes:
        backing (Union[KbUpdateBackingType0, None, Unset]):
        chunk_overlap_pct (Union[None, Unset, int]):
        chunk_strategy (Union[None, Unset, str]):
        chunk_target_tokens (Union[None, Unset, int]):
        description (Union[None, Unset, str]):
        distance_metric (Union[None, Unset, str]):
        draft (Union['KbUpdateDraftType0', None, Unset]):
        embed_profile (Union[None, Unset, str]):
        name (Union[None, Unset, str]):
        pipeline (Union['KbPipeline', None, Unset]):
        prep (Union['PrepIn', None, Unset]):
        provider (Union[None, Unset, str]):
        provider_config (Union['KbUpdateProviderConfigType0', None, Unset]):
        query_pipeline (Union['KbQueryPipeline', None, Unset]):
        rerank_profile (Union[None, Unset, str]):
        rerank_top_n (Union[None, Unset, int]):
        restricted (Union[None, Unset, bool]):
        retriever_filters (Union['KbUpdateRetrieverFiltersType0', None, Unset]):
        retriever_hybrid_alpha (Union[None, Unset, float]):
        retriever_min_score (Union[None, Unset, float]):
        retriever_mode (Union[None, Unset, str]):
        retriever_neighbor_radius (Union[None, Unset, int]):
        retriever_top_k (Union[None, Unset, int]):
        sync_frequency (Union[None, Unset, str]):
        vector_store_connection_id (Union[None, Unset, str]):
    """

    backing: Union[KbUpdateBackingType0, None, Unset] = UNSET
    chunk_overlap_pct: Union[None, Unset, int] = UNSET
    chunk_strategy: Union[None, Unset, str] = UNSET
    chunk_target_tokens: Union[None, Unset, int] = UNSET
    description: Union[None, Unset, str] = UNSET
    distance_metric: Union[None, Unset, str] = UNSET
    draft: Union["KbUpdateDraftType0", None, Unset] = UNSET
    embed_profile: Union[None, Unset, str] = UNSET
    name: Union[None, Unset, str] = UNSET
    pipeline: Union["KbPipeline", None, Unset] = UNSET
    prep: Union["PrepIn", None, Unset] = UNSET
    provider: Union[None, Unset, str] = UNSET
    provider_config: Union["KbUpdateProviderConfigType0", None, Unset] = UNSET
    query_pipeline: Union["KbQueryPipeline", None, Unset] = UNSET
    rerank_profile: Union[None, Unset, str] = UNSET
    rerank_top_n: Union[None, Unset, int] = UNSET
    restricted: Union[None, Unset, bool] = UNSET
    retriever_filters: Union["KbUpdateRetrieverFiltersType0", None, Unset] = UNSET
    retriever_hybrid_alpha: Union[None, Unset, float] = UNSET
    retriever_min_score: Union[None, Unset, float] = UNSET
    retriever_mode: Union[None, Unset, str] = UNSET
    retriever_neighbor_radius: Union[None, Unset, int] = UNSET
    retriever_top_k: Union[None, Unset, int] = UNSET
    sync_frequency: Union[None, Unset, str] = UNSET
    vector_store_connection_id: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.kb_pipeline import KbPipeline
        from ..models.kb_query_pipeline import KbQueryPipeline
        from ..models.kb_update_draft_type_0 import KbUpdateDraftType0
        from ..models.kb_update_provider_config_type_0 import KbUpdateProviderConfigType0
        from ..models.kb_update_retriever_filters_type_0 import KbUpdateRetrieverFiltersType0
        from ..models.prep_in import PrepIn

        backing: Union[None, Unset, str]
        if isinstance(self.backing, Unset):
            backing = UNSET
        elif isinstance(self.backing, KbUpdateBackingType0):
            backing = self.backing.value
        else:
            backing = self.backing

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

        description: Union[None, Unset, str]
        if isinstance(self.description, Unset):
            description = UNSET
        else:
            description = self.description

        distance_metric: Union[None, Unset, str]
        if isinstance(self.distance_metric, Unset):
            distance_metric = UNSET
        else:
            distance_metric = self.distance_metric

        draft: Union[None, Unset, dict[str, Any]]
        if isinstance(self.draft, Unset):
            draft = UNSET
        elif isinstance(self.draft, KbUpdateDraftType0):
            draft = self.draft.to_dict()
        else:
            draft = self.draft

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

        pipeline: Union[None, Unset, dict[str, Any]]
        if isinstance(self.pipeline, Unset):
            pipeline = UNSET
        elif isinstance(self.pipeline, KbPipeline):
            pipeline = self.pipeline.to_dict()
        else:
            pipeline = self.pipeline

        prep: Union[None, Unset, dict[str, Any]]
        if isinstance(self.prep, Unset):
            prep = UNSET
        elif isinstance(self.prep, PrepIn):
            prep = self.prep.to_dict()
        else:
            prep = self.prep

        provider: Union[None, Unset, str]
        if isinstance(self.provider, Unset):
            provider = UNSET
        else:
            provider = self.provider

        provider_config: Union[None, Unset, dict[str, Any]]
        if isinstance(self.provider_config, Unset):
            provider_config = UNSET
        elif isinstance(self.provider_config, KbUpdateProviderConfigType0):
            provider_config = self.provider_config.to_dict()
        else:
            provider_config = self.provider_config

        query_pipeline: Union[None, Unset, dict[str, Any]]
        if isinstance(self.query_pipeline, Unset):
            query_pipeline = UNSET
        elif isinstance(self.query_pipeline, KbQueryPipeline):
            query_pipeline = self.query_pipeline.to_dict()
        else:
            query_pipeline = self.query_pipeline

        rerank_profile: Union[None, Unset, str]
        if isinstance(self.rerank_profile, Unset):
            rerank_profile = UNSET
        else:
            rerank_profile = self.rerank_profile

        rerank_top_n: Union[None, Unset, int]
        if isinstance(self.rerank_top_n, Unset):
            rerank_top_n = UNSET
        else:
            rerank_top_n = self.rerank_top_n

        restricted: Union[None, Unset, bool]
        if isinstance(self.restricted, Unset):
            restricted = UNSET
        else:
            restricted = self.restricted

        retriever_filters: Union[None, Unset, dict[str, Any]]
        if isinstance(self.retriever_filters, Unset):
            retriever_filters = UNSET
        elif isinstance(self.retriever_filters, KbUpdateRetrieverFiltersType0):
            retriever_filters = self.retriever_filters.to_dict()
        else:
            retriever_filters = self.retriever_filters

        retriever_hybrid_alpha: Union[None, Unset, float]
        if isinstance(self.retriever_hybrid_alpha, Unset):
            retriever_hybrid_alpha = UNSET
        else:
            retriever_hybrid_alpha = self.retriever_hybrid_alpha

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

        retriever_neighbor_radius: Union[None, Unset, int]
        if isinstance(self.retriever_neighbor_radius, Unset):
            retriever_neighbor_radius = UNSET
        else:
            retriever_neighbor_radius = self.retriever_neighbor_radius

        retriever_top_k: Union[None, Unset, int]
        if isinstance(self.retriever_top_k, Unset):
            retriever_top_k = UNSET
        else:
            retriever_top_k = self.retriever_top_k

        sync_frequency: Union[None, Unset, str]
        if isinstance(self.sync_frequency, Unset):
            sync_frequency = UNSET
        else:
            sync_frequency = self.sync_frequency

        vector_store_connection_id: Union[None, Unset, str]
        if isinstance(self.vector_store_connection_id, Unset):
            vector_store_connection_id = UNSET
        else:
            vector_store_connection_id = self.vector_store_connection_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if backing is not UNSET:
            field_dict["backing"] = backing
        if chunk_overlap_pct is not UNSET:
            field_dict["chunk_overlap_pct"] = chunk_overlap_pct
        if chunk_strategy is not UNSET:
            field_dict["chunk_strategy"] = chunk_strategy
        if chunk_target_tokens is not UNSET:
            field_dict["chunk_target_tokens"] = chunk_target_tokens
        if description is not UNSET:
            field_dict["description"] = description
        if distance_metric is not UNSET:
            field_dict["distance_metric"] = distance_metric
        if draft is not UNSET:
            field_dict["draft"] = draft
        if embed_profile is not UNSET:
            field_dict["embed_profile"] = embed_profile
        if name is not UNSET:
            field_dict["name"] = name
        if pipeline is not UNSET:
            field_dict["pipeline"] = pipeline
        if prep is not UNSET:
            field_dict["prep"] = prep
        if provider is not UNSET:
            field_dict["provider"] = provider
        if provider_config is not UNSET:
            field_dict["provider_config"] = provider_config
        if query_pipeline is not UNSET:
            field_dict["query_pipeline"] = query_pipeline
        if rerank_profile is not UNSET:
            field_dict["rerank_profile"] = rerank_profile
        if rerank_top_n is not UNSET:
            field_dict["rerank_top_n"] = rerank_top_n
        if restricted is not UNSET:
            field_dict["restricted"] = restricted
        if retriever_filters is not UNSET:
            field_dict["retriever_filters"] = retriever_filters
        if retriever_hybrid_alpha is not UNSET:
            field_dict["retriever_hybrid_alpha"] = retriever_hybrid_alpha
        if retriever_min_score is not UNSET:
            field_dict["retriever_min_score"] = retriever_min_score
        if retriever_mode is not UNSET:
            field_dict["retriever_mode"] = retriever_mode
        if retriever_neighbor_radius is not UNSET:
            field_dict["retriever_neighbor_radius"] = retriever_neighbor_radius
        if retriever_top_k is not UNSET:
            field_dict["retriever_top_k"] = retriever_top_k
        if sync_frequency is not UNSET:
            field_dict["sync_frequency"] = sync_frequency
        if vector_store_connection_id is not UNSET:
            field_dict["vector_store_connection_id"] = vector_store_connection_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.kb_pipeline import KbPipeline
        from ..models.kb_query_pipeline import KbQueryPipeline
        from ..models.kb_update_draft_type_0 import KbUpdateDraftType0
        from ..models.kb_update_provider_config_type_0 import KbUpdateProviderConfigType0
        from ..models.kb_update_retriever_filters_type_0 import KbUpdateRetrieverFiltersType0
        from ..models.prep_in import PrepIn

        d = dict(src_dict)

        def _parse_backing(data: object) -> Union[KbUpdateBackingType0, None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                backing_type_0 = KbUpdateBackingType0(data)

                return backing_type_0
            except:  # noqa: E722
                pass
            return cast(Union[KbUpdateBackingType0, None, Unset], data)

        backing = _parse_backing(d.pop("backing", UNSET))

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

        def _parse_description(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        description = _parse_description(d.pop("description", UNSET))

        def _parse_distance_metric(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        distance_metric = _parse_distance_metric(d.pop("distance_metric", UNSET))

        def _parse_draft(data: object) -> Union["KbUpdateDraftType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                draft_type_0 = KbUpdateDraftType0.from_dict(data)

                return draft_type_0
            except:  # noqa: E722
                pass
            return cast(Union["KbUpdateDraftType0", None, Unset], data)

        draft = _parse_draft(d.pop("draft", UNSET))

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

        def _parse_pipeline(data: object) -> Union["KbPipeline", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                pipeline_type_0 = KbPipeline.from_dict(data)

                return pipeline_type_0
            except:  # noqa: E722
                pass
            return cast(Union["KbPipeline", None, Unset], data)

        pipeline = _parse_pipeline(d.pop("pipeline", UNSET))

        def _parse_prep(data: object) -> Union["PrepIn", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                prep_type_0 = PrepIn.from_dict(data)

                return prep_type_0
            except:  # noqa: E722
                pass
            return cast(Union["PrepIn", None, Unset], data)

        prep = _parse_prep(d.pop("prep", UNSET))

        def _parse_provider(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        provider = _parse_provider(d.pop("provider", UNSET))

        def _parse_provider_config(data: object) -> Union["KbUpdateProviderConfigType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                provider_config_type_0 = KbUpdateProviderConfigType0.from_dict(data)

                return provider_config_type_0
            except:  # noqa: E722
                pass
            return cast(Union["KbUpdateProviderConfigType0", None, Unset], data)

        provider_config = _parse_provider_config(d.pop("provider_config", UNSET))

        def _parse_query_pipeline(data: object) -> Union["KbQueryPipeline", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                query_pipeline_type_0 = KbQueryPipeline.from_dict(data)

                return query_pipeline_type_0
            except:  # noqa: E722
                pass
            return cast(Union["KbQueryPipeline", None, Unset], data)

        query_pipeline = _parse_query_pipeline(d.pop("query_pipeline", UNSET))

        def _parse_rerank_profile(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        rerank_profile = _parse_rerank_profile(d.pop("rerank_profile", UNSET))

        def _parse_rerank_top_n(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        rerank_top_n = _parse_rerank_top_n(d.pop("rerank_top_n", UNSET))

        def _parse_restricted(data: object) -> Union[None, Unset, bool]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, bool], data)

        restricted = _parse_restricted(d.pop("restricted", UNSET))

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

        def _parse_retriever_hybrid_alpha(data: object) -> Union[None, Unset, float]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, float], data)

        retriever_hybrid_alpha = _parse_retriever_hybrid_alpha(d.pop("retriever_hybrid_alpha", UNSET))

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

        def _parse_retriever_neighbor_radius(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        retriever_neighbor_radius = _parse_retriever_neighbor_radius(d.pop("retriever_neighbor_radius", UNSET))

        def _parse_retriever_top_k(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        retriever_top_k = _parse_retriever_top_k(d.pop("retriever_top_k", UNSET))

        def _parse_sync_frequency(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        sync_frequency = _parse_sync_frequency(d.pop("sync_frequency", UNSET))

        def _parse_vector_store_connection_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        vector_store_connection_id = _parse_vector_store_connection_id(d.pop("vector_store_connection_id", UNSET))

        kb_update = cls(
            backing=backing,
            chunk_overlap_pct=chunk_overlap_pct,
            chunk_strategy=chunk_strategy,
            chunk_target_tokens=chunk_target_tokens,
            description=description,
            distance_metric=distance_metric,
            draft=draft,
            embed_profile=embed_profile,
            name=name,
            pipeline=pipeline,
            prep=prep,
            provider=provider,
            provider_config=provider_config,
            query_pipeline=query_pipeline,
            rerank_profile=rerank_profile,
            rerank_top_n=rerank_top_n,
            restricted=restricted,
            retriever_filters=retriever_filters,
            retriever_hybrid_alpha=retriever_hybrid_alpha,
            retriever_min_score=retriever_min_score,
            retriever_mode=retriever_mode,
            retriever_neighbor_radius=retriever_neighbor_radius,
            retriever_top_k=retriever_top_k,
            sync_frequency=sync_frequency,
            vector_store_connection_id=vector_store_connection_id,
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
