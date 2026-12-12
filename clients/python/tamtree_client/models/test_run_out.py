from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.test_result_out import TestResultOut


T = TypeVar("T", bound="TestRunOut")


@_attrs_define
class TestRunOut:
    """
    Attributes:
        hit_rate (Union[None, float]):
        k (int):
        label (str):
        recall_at_k (Union[None, float]):
        results (list['TestResultOut']):
        scored (int):
    """

    hit_rate: Union[None, float]
    k: int
    label: str
    recall_at_k: Union[None, float]
    results: list["TestResultOut"]
    scored: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        hit_rate: Union[None, float]
        hit_rate = self.hit_rate

        k = self.k

        label = self.label

        recall_at_k: Union[None, float]
        recall_at_k = self.recall_at_k

        results = []
        for results_item_data in self.results:
            results_item = results_item_data.to_dict()
            results.append(results_item)

        scored = self.scored

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "hit_rate": hit_rate,
                "k": k,
                "label": label,
                "recall_at_k": recall_at_k,
                "results": results,
                "scored": scored,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.test_result_out import TestResultOut

        d = dict(src_dict)

        def _parse_hit_rate(data: object) -> Union[None, float]:
            if data is None:
                return data
            return cast(Union[None, float], data)

        hit_rate = _parse_hit_rate(d.pop("hit_rate"))

        k = d.pop("k")

        label = d.pop("label")

        def _parse_recall_at_k(data: object) -> Union[None, float]:
            if data is None:
                return data
            return cast(Union[None, float], data)

        recall_at_k = _parse_recall_at_k(d.pop("recall_at_k"))

        results = []
        _results = d.pop("results")
        for results_item_data in _results:
            results_item = TestResultOut.from_dict(results_item_data)

            results.append(results_item)

        scored = d.pop("scored")

        test_run_out = cls(
            hit_rate=hit_rate,
            k=k,
            label=label,
            recall_at_k=recall_at_k,
            results=results,
            scored=scored,
        )

        test_run_out.additional_properties = d
        return test_run_out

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
