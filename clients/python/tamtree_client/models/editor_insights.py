from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="EditorInsights")


@_attrs_define
class EditorInsights:
    """
    Attributes:
        editor_llm_cost_usd (float):
        flows_created (int):
        flows_green (int):
        full_test_runs (int):
        median_minutes_to_first_green (Union[None, float]):
        range_days (int):
        scoped_runs (int):
        step_tests (int):
    """

    editor_llm_cost_usd: float
    flows_created: int
    flows_green: int
    full_test_runs: int
    median_minutes_to_first_green: Union[None, float]
    range_days: int
    scoped_runs: int
    step_tests: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        editor_llm_cost_usd = self.editor_llm_cost_usd

        flows_created = self.flows_created

        flows_green = self.flows_green

        full_test_runs = self.full_test_runs

        median_minutes_to_first_green: Union[None, float]
        median_minutes_to_first_green = self.median_minutes_to_first_green

        range_days = self.range_days

        scoped_runs = self.scoped_runs

        step_tests = self.step_tests

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "editor_llm_cost_usd": editor_llm_cost_usd,
                "flows_created": flows_created,
                "flows_green": flows_green,
                "full_test_runs": full_test_runs,
                "median_minutes_to_first_green": median_minutes_to_first_green,
                "range_days": range_days,
                "scoped_runs": scoped_runs,
                "step_tests": step_tests,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        editor_llm_cost_usd = d.pop("editor_llm_cost_usd")

        flows_created = d.pop("flows_created")

        flows_green = d.pop("flows_green")

        full_test_runs = d.pop("full_test_runs")

        def _parse_median_minutes_to_first_green(data: object) -> Union[None, float]:
            if data is None:
                return data
            return cast(Union[None, float], data)

        median_minutes_to_first_green = _parse_median_minutes_to_first_green(d.pop("median_minutes_to_first_green"))

        range_days = d.pop("range_days")

        scoped_runs = d.pop("scoped_runs")

        step_tests = d.pop("step_tests")

        editor_insights = cls(
            editor_llm_cost_usd=editor_llm_cost_usd,
            flows_created=flows_created,
            flows_green=flows_green,
            full_test_runs=full_test_runs,
            median_minutes_to_first_green=median_minutes_to_first_green,
            range_days=range_days,
            scoped_runs=scoped_runs,
            step_tests=step_tests,
        )

        editor_insights.additional_properties = d
        return editor_insights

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
