from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.eval_suite_out import EvalSuiteOut
    from ..models.flow_case_out import FlowCaseOut


T = TypeVar("T", bound="FlowSuiteOut")


@_attrs_define
class FlowSuiteOut:
    """
    Attributes:
        suite (EvalSuiteOut):
        cases (Union[Unset, list['FlowCaseOut']]):
        run_only (Union[Unset, bool]):  Default: False.
        threshold (Union[None, Unset, float]):
    """

    suite: "EvalSuiteOut"
    cases: Union[Unset, list["FlowCaseOut"]] = UNSET
    run_only: Union[Unset, bool] = False
    threshold: Union[None, Unset, float] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        suite = self.suite.to_dict()

        cases: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.cases, Unset):
            cases = []
            for cases_item_data in self.cases:
                cases_item = cases_item_data.to_dict()
                cases.append(cases_item)

        run_only = self.run_only

        threshold: Union[None, Unset, float]
        if isinstance(self.threshold, Unset):
            threshold = UNSET
        else:
            threshold = self.threshold

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "suite": suite,
            }
        )
        if cases is not UNSET:
            field_dict["cases"] = cases
        if run_only is not UNSET:
            field_dict["run_only"] = run_only
        if threshold is not UNSET:
            field_dict["threshold"] = threshold

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.eval_suite_out import EvalSuiteOut
        from ..models.flow_case_out import FlowCaseOut

        d = dict(src_dict)
        suite = EvalSuiteOut.from_dict(d.pop("suite"))

        cases = []
        _cases = d.pop("cases", UNSET)
        for cases_item_data in _cases or []:
            cases_item = FlowCaseOut.from_dict(cases_item_data)

            cases.append(cases_item)

        run_only = d.pop("run_only", UNSET)

        def _parse_threshold(data: object) -> Union[None, Unset, float]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, float], data)

        threshold = _parse_threshold(d.pop("threshold", UNSET))

        flow_suite_out = cls(
            suite=suite,
            cases=cases,
            run_only=run_only,
            threshold=threshold,
        )

        flow_suite_out.additional_properties = d
        return flow_suite_out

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
