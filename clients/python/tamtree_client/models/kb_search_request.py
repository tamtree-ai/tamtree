from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.kb_search_request_filters_type_0 import KbSearchRequestFiltersType0


T = TypeVar("T", bound="KbSearchRequest")


@_attrs_define
class KbSearchRequest:
    """
    Attributes:
        query (str):
        alpha (Union[None, Unset, float]):
        explain (Union[Unset, bool]):  Default: False.
        filters (Union['KbSearchRequestFiltersType0', None, Unset]):
        graph_expand (Union[None, Unset, bool]):
        k (Union[None, Unset, int]):
        mode (Union[None, Unset, str]):
        neighbor_radius (Union[None, Unset, int]):
        rerank (Union[None, Unset, bool]):
        threshold (Union[None, Unset, float]):
    """

    query: str
    alpha: Union[None, Unset, float] = UNSET
    explain: Union[Unset, bool] = False
    filters: Union["KbSearchRequestFiltersType0", None, Unset] = UNSET
    graph_expand: Union[None, Unset, bool] = UNSET
    k: Union[None, Unset, int] = UNSET
    mode: Union[None, Unset, str] = UNSET
    neighbor_radius: Union[None, Unset, int] = UNSET
    rerank: Union[None, Unset, bool] = UNSET
    threshold: Union[None, Unset, float] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.kb_search_request_filters_type_0 import KbSearchRequestFiltersType0

        query = self.query

        alpha: Union[None, Unset, float]
        if isinstance(self.alpha, Unset):
            alpha = UNSET
        else:
            alpha = self.alpha

        explain = self.explain

        filters: Union[None, Unset, dict[str, Any]]
        if isinstance(self.filters, Unset):
            filters = UNSET
        elif isinstance(self.filters, KbSearchRequestFiltersType0):
            filters = self.filters.to_dict()
        else:
            filters = self.filters

        graph_expand: Union[None, Unset, bool]
        if isinstance(self.graph_expand, Unset):
            graph_expand = UNSET
        else:
            graph_expand = self.graph_expand

        k: Union[None, Unset, int]
        if isinstance(self.k, Unset):
            k = UNSET
        else:
            k = self.k

        mode: Union[None, Unset, str]
        if isinstance(self.mode, Unset):
            mode = UNSET
        else:
            mode = self.mode

        neighbor_radius: Union[None, Unset, int]
        if isinstance(self.neighbor_radius, Unset):
            neighbor_radius = UNSET
        else:
            neighbor_radius = self.neighbor_radius

        rerank: Union[None, Unset, bool]
        if isinstance(self.rerank, Unset):
            rerank = UNSET
        else:
            rerank = self.rerank

        threshold: Union[None, Unset, float]
        if isinstance(self.threshold, Unset):
            threshold = UNSET
        else:
            threshold = self.threshold

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "query": query,
            }
        )
        if alpha is not UNSET:
            field_dict["alpha"] = alpha
        if explain is not UNSET:
            field_dict["explain"] = explain
        if filters is not UNSET:
            field_dict["filters"] = filters
        if graph_expand is not UNSET:
            field_dict["graph_expand"] = graph_expand
        if k is not UNSET:
            field_dict["k"] = k
        if mode is not UNSET:
            field_dict["mode"] = mode
        if neighbor_radius is not UNSET:
            field_dict["neighbor_radius"] = neighbor_radius
        if rerank is not UNSET:
            field_dict["rerank"] = rerank
        if threshold is not UNSET:
            field_dict["threshold"] = threshold

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.kb_search_request_filters_type_0 import KbSearchRequestFiltersType0

        d = dict(src_dict)
        query = d.pop("query")

        def _parse_alpha(data: object) -> Union[None, Unset, float]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, float], data)

        alpha = _parse_alpha(d.pop("alpha", UNSET))

        explain = d.pop("explain", UNSET)

        def _parse_filters(data: object) -> Union["KbSearchRequestFiltersType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                filters_type_0 = KbSearchRequestFiltersType0.from_dict(data)

                return filters_type_0
            except:  # noqa: E722
                pass
            return cast(Union["KbSearchRequestFiltersType0", None, Unset], data)

        filters = _parse_filters(d.pop("filters", UNSET))

        def _parse_graph_expand(data: object) -> Union[None, Unset, bool]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, bool], data)

        graph_expand = _parse_graph_expand(d.pop("graph_expand", UNSET))

        def _parse_k(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        k = _parse_k(d.pop("k", UNSET))

        def _parse_mode(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        mode = _parse_mode(d.pop("mode", UNSET))

        def _parse_neighbor_radius(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        neighbor_radius = _parse_neighbor_radius(d.pop("neighbor_radius", UNSET))

        def _parse_rerank(data: object) -> Union[None, Unset, bool]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, bool], data)

        rerank = _parse_rerank(d.pop("rerank", UNSET))

        def _parse_threshold(data: object) -> Union[None, Unset, float]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, float], data)

        threshold = _parse_threshold(d.pop("threshold", UNSET))

        kb_search_request = cls(
            query=query,
            alpha=alpha,
            explain=explain,
            filters=filters,
            graph_expand=graph_expand,
            k=k,
            mode=mode,
            neighbor_radius=neighbor_radius,
            rerank=rerank,
            threshold=threshold,
        )

        kb_search_request.additional_properties = d
        return kb_search_request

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
