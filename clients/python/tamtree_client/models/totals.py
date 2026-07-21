from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="Totals")


@_attrs_define
class Totals:
    """
    Attributes:
        active_flows (int):
        cancelled (int):
        cost_usd (float):
        failed (int):
        runs (int):
        succeeded (int):
        tokens_in (int):
        tokens_out (int):
    """

    active_flows: int
    cancelled: int
    cost_usd: float
    failed: int
    runs: int
    succeeded: int
    tokens_in: int
    tokens_out: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        active_flows = self.active_flows

        cancelled = self.cancelled

        cost_usd = self.cost_usd

        failed = self.failed

        runs = self.runs

        succeeded = self.succeeded

        tokens_in = self.tokens_in

        tokens_out = self.tokens_out

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "active_flows": active_flows,
                "cancelled": cancelled,
                "cost_usd": cost_usd,
                "failed": failed,
                "runs": runs,
                "succeeded": succeeded,
                "tokens_in": tokens_in,
                "tokens_out": tokens_out,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        active_flows = d.pop("active_flows")

        cancelled = d.pop("cancelled")

        cost_usd = d.pop("cost_usd")

        failed = d.pop("failed")

        runs = d.pop("runs")

        succeeded = d.pop("succeeded")

        tokens_in = d.pop("tokens_in")

        tokens_out = d.pop("tokens_out")

        totals = cls(
            active_flows=active_flows,
            cancelled=cancelled,
            cost_usd=cost_usd,
            failed=failed,
            runs=runs,
            succeeded=succeeded,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
        )

        totals.additional_properties = d
        return totals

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
