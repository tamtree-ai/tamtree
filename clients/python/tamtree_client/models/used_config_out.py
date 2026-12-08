from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.stage_trace_out import StageTraceOut


T = TypeVar("T", bound="UsedConfigOut")


@_attrs_define
class UsedConfigOut:
    """
    Attributes:
        alpha (Union[None, float]):
        distance_metric (str):
        embed_profile (str):
        k (int):
        mode (str):
        vector_store (str):
        degraded (Union[None, Unset, str]):
        neighbor_radius (Union[Unset, int]):  Default: 0.
        reranked (Union[Unset, bool]):  Default: False.
        stages (Union[Unset, list['StageTraceOut']]):
    """

    alpha: Union[None, float]
    distance_metric: str
    embed_profile: str
    k: int
    mode: str
    vector_store: str
    degraded: Union[None, Unset, str] = UNSET
    neighbor_radius: Union[Unset, int] = 0
    reranked: Union[Unset, bool] = False
    stages: Union[Unset, list["StageTraceOut"]] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        alpha: Union[None, float]
        alpha = self.alpha

        distance_metric = self.distance_metric

        embed_profile = self.embed_profile

        k = self.k

        mode = self.mode

        vector_store = self.vector_store

        degraded: Union[None, Unset, str]
        if isinstance(self.degraded, Unset):
            degraded = UNSET
        else:
            degraded = self.degraded

        neighbor_radius = self.neighbor_radius

        reranked = self.reranked

        stages: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.stages, Unset):
            stages = []
            for stages_item_data in self.stages:
                stages_item = stages_item_data.to_dict()
                stages.append(stages_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "alpha": alpha,
                "distance_metric": distance_metric,
                "embed_profile": embed_profile,
                "k": k,
                "mode": mode,
                "vector_store": vector_store,
            }
        )
        if degraded is not UNSET:
            field_dict["degraded"] = degraded
        if neighbor_radius is not UNSET:
            field_dict["neighbor_radius"] = neighbor_radius
        if reranked is not UNSET:
            field_dict["reranked"] = reranked
        if stages is not UNSET:
            field_dict["stages"] = stages

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.stage_trace_out import StageTraceOut

        d = dict(src_dict)

        def _parse_alpha(data: object) -> Union[None, float]:
            if data is None:
                return data
            return cast(Union[None, float], data)

        alpha = _parse_alpha(d.pop("alpha"))

        distance_metric = d.pop("distance_metric")

        embed_profile = d.pop("embed_profile")

        k = d.pop("k")

        mode = d.pop("mode")

        vector_store = d.pop("vector_store")

        def _parse_degraded(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        degraded = _parse_degraded(d.pop("degraded", UNSET))

        neighbor_radius = d.pop("neighbor_radius", UNSET)

        reranked = d.pop("reranked", UNSET)

        stages = []
        _stages = d.pop("stages", UNSET)
        for stages_item_data in _stages or []:
            stages_item = StageTraceOut.from_dict(stages_item_data)

            stages.append(stages_item)

        used_config_out = cls(
            alpha=alpha,
            distance_metric=distance_metric,
            embed_profile=embed_profile,
            k=k,
            mode=mode,
            vector_store=vector_store,
            degraded=degraded,
            neighbor_radius=neighbor_radius,
            reranked=reranked,
            stages=stages,
        )

        used_config_out.additional_properties = d
        return used_config_out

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
