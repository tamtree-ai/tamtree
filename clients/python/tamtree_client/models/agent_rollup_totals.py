from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="AgentRollupTotals")


@_attrs_define
class AgentRollupTotals:
    """
    Attributes:
        added_this_month (int):
        agents_total (int):
        avg_run_ms (Union[None, float]):
        distinct_flows (int):
        runs (int):
        runs_prev (int):
        spend_prev (str):
        spend_usd (str):
    """

    added_this_month: int
    agents_total: int
    avg_run_ms: Union[None, float]
    distinct_flows: int
    runs: int
    runs_prev: int
    spend_prev: str
    spend_usd: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        added_this_month = self.added_this_month

        agents_total = self.agents_total

        avg_run_ms: Union[None, float]
        avg_run_ms = self.avg_run_ms

        distinct_flows = self.distinct_flows

        runs = self.runs

        runs_prev = self.runs_prev

        spend_prev = self.spend_prev

        spend_usd = self.spend_usd

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "added_this_month": added_this_month,
                "agents_total": agents_total,
                "avg_run_ms": avg_run_ms,
                "distinct_flows": distinct_flows,
                "runs": runs,
                "runs_prev": runs_prev,
                "spend_prev": spend_prev,
                "spend_usd": spend_usd,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        added_this_month = d.pop("added_this_month")

        agents_total = d.pop("agents_total")

        def _parse_avg_run_ms(data: object) -> Union[None, float]:
            if data is None:
                return data
            return cast(Union[None, float], data)

        avg_run_ms = _parse_avg_run_ms(d.pop("avg_run_ms"))

        distinct_flows = d.pop("distinct_flows")

        runs = d.pop("runs")

        runs_prev = d.pop("runs_prev")

        spend_prev = d.pop("spend_prev")

        spend_usd = d.pop("spend_usd")

        agent_rollup_totals = cls(
            added_this_month=added_this_month,
            agents_total=agents_total,
            avg_run_ms=avg_run_ms,
            distinct_flows=distinct_flows,
            runs=runs,
            runs_prev=runs_prev,
            spend_prev=spend_prev,
            spend_usd=spend_usd,
        )

        agent_rollup_totals.additional_properties = d
        return agent_rollup_totals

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
