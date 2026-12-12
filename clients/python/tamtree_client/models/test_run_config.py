from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="TestRunConfig")


@_attrs_define
class TestRunConfig:
    """One configuration to run the set with: a label, and whichever search
    settings it changes. Anything left out is the knowledge base's own.

        Attributes:
            alpha (Union[None, Unset, float]):
            k (Union[None, Unset, int]):
            label (Union[Unset, str]):  Default: 'As configured'.
            mode (Union[None, Unset, str]):
            no_floor (Union[Unset, bool]):  Default: False.
            rerank (Union[None, Unset, bool]):
            threshold (Union[None, Unset, float]):
    """

    alpha: Union[None, Unset, float] = UNSET
    k: Union[None, Unset, int] = UNSET
    label: Union[Unset, str] = "As configured"
    mode: Union[None, Unset, str] = UNSET
    no_floor: Union[Unset, bool] = False
    rerank: Union[None, Unset, bool] = UNSET
    threshold: Union[None, Unset, float] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        alpha: Union[None, Unset, float]
        if isinstance(self.alpha, Unset):
            alpha = UNSET
        else:
            alpha = self.alpha

        k: Union[None, Unset, int]
        if isinstance(self.k, Unset):
            k = UNSET
        else:
            k = self.k

        label = self.label

        mode: Union[None, Unset, str]
        if isinstance(self.mode, Unset):
            mode = UNSET
        else:
            mode = self.mode

        no_floor = self.no_floor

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
        field_dict.update({})
        if alpha is not UNSET:
            field_dict["alpha"] = alpha
        if k is not UNSET:
            field_dict["k"] = k
        if label is not UNSET:
            field_dict["label"] = label
        if mode is not UNSET:
            field_dict["mode"] = mode
        if no_floor is not UNSET:
            field_dict["no_floor"] = no_floor
        if rerank is not UNSET:
            field_dict["rerank"] = rerank
        if threshold is not UNSET:
            field_dict["threshold"] = threshold

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)

        def _parse_alpha(data: object) -> Union[None, Unset, float]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, float], data)

        alpha = _parse_alpha(d.pop("alpha", UNSET))

        def _parse_k(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        k = _parse_k(d.pop("k", UNSET))

        label = d.pop("label", UNSET)

        def _parse_mode(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        mode = _parse_mode(d.pop("mode", UNSET))

        no_floor = d.pop("no_floor", UNSET)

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

        test_run_config = cls(
            alpha=alpha,
            k=k,
            label=label,
            mode=mode,
            no_floor=no_floor,
            rerank=rerank,
            threshold=threshold,
        )

        test_run_config.additional_properties = d
        return test_run_config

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
