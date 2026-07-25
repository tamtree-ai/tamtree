from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="GateResultOut")


@_attrs_define
class GateResultOut:
    """One suite's contribution to a publish gate (P7.5).

    Attributes:
        run_status (str):
        suite_id (str):
        suite_name (str):
        threshold (float):
        passed (Union[None, Unset, bool]):
        score (Union[None, Unset, float]):
    """

    run_status: str
    suite_id: str
    suite_name: str
    threshold: float
    passed: Union[None, Unset, bool] = UNSET
    score: Union[None, Unset, float] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        run_status = self.run_status

        suite_id = self.suite_id

        suite_name = self.suite_name

        threshold = self.threshold

        passed: Union[None, Unset, bool]
        if isinstance(self.passed, Unset):
            passed = UNSET
        else:
            passed = self.passed

        score: Union[None, Unset, float]
        if isinstance(self.score, Unset):
            score = UNSET
        else:
            score = self.score

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "run_status": run_status,
                "suite_id": suite_id,
                "suite_name": suite_name,
                "threshold": threshold,
            }
        )
        if passed is not UNSET:
            field_dict["passed"] = passed
        if score is not UNSET:
            field_dict["score"] = score

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        run_status = d.pop("run_status")

        suite_id = d.pop("suite_id")

        suite_name = d.pop("suite_name")

        threshold = d.pop("threshold")

        def _parse_passed(data: object) -> Union[None, Unset, bool]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, bool], data)

        passed = _parse_passed(d.pop("passed", UNSET))

        def _parse_score(data: object) -> Union[None, Unset, float]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, float], data)

        score = _parse_score(d.pop("score", UNSET))

        gate_result_out = cls(
            run_status=run_status,
            suite_id=suite_id,
            suite_name=suite_name,
            threshold=threshold,
            passed=passed,
            score=score,
        )

        gate_result_out.additional_properties = d
        return gate_result_out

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
