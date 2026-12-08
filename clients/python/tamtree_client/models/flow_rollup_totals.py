from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="FlowRollupTotals")


@_attrs_define
class FlowRollupTotals:
    """
    Attributes:
        added_this_month (int):
        flows_total (int):
        runs (int):
        runs_prev (int):
        spend_prev (float):
        spend_usd (float):
        avg_run_ms (Union[None, Unset, float]):
    """

    added_this_month: int
    flows_total: int
    runs: int
    runs_prev: int
    spend_prev: float
    spend_usd: float
    avg_run_ms: Union[None, Unset, float] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        added_this_month = self.added_this_month

        flows_total = self.flows_total

        runs = self.runs

        runs_prev = self.runs_prev

        spend_prev = self.spend_prev

        spend_usd = self.spend_usd

        avg_run_ms: Union[None, Unset, float]
        if isinstance(self.avg_run_ms, Unset):
            avg_run_ms = UNSET
        else:
            avg_run_ms = self.avg_run_ms

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "added_this_month": added_this_month,
                "flows_total": flows_total,
                "runs": runs,
                "runs_prev": runs_prev,
                "spend_prev": spend_prev,
                "spend_usd": spend_usd,
            }
        )
        if avg_run_ms is not UNSET:
            field_dict["avg_run_ms"] = avg_run_ms

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        added_this_month = d.pop("added_this_month")

        flows_total = d.pop("flows_total")

        runs = d.pop("runs")

        runs_prev = d.pop("runs_prev")

        spend_prev = d.pop("spend_prev")

        spend_usd = d.pop("spend_usd")

        def _parse_avg_run_ms(data: object) -> Union[None, Unset, float]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, float], data)

        avg_run_ms = _parse_avg_run_ms(d.pop("avg_run_ms", UNSET))

        flow_rollup_totals = cls(
            added_this_month=added_this_month,
            flows_total=flows_total,
            runs=runs,
            runs_prev=runs_prev,
            spend_prev=spend_prev,
            spend_usd=spend_usd,
            avg_run_ms=avg_run_ms,
        )

        flow_rollup_totals.additional_properties = d
        return flow_rollup_totals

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
