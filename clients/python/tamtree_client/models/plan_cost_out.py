from collections.abc import Mapping
from typing import Any, TypeVar, Union

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="PlanCostOut")


@_attrs_define
class PlanCostOut:
    """What the step cost in the source run: what reusing it saves.

    Attributes:
        cost_usd (Union[Unset, float]):  Default: 0.0.
        duration_ms (Union[Unset, int]):  Default: 0.
        tokens_in (Union[Unset, int]):  Default: 0.
        tokens_out (Union[Unset, int]):  Default: 0.
    """

    cost_usd: Union[Unset, float] = 0.0
    duration_ms: Union[Unset, int] = 0
    tokens_in: Union[Unset, int] = 0
    tokens_out: Union[Unset, int] = 0
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        cost_usd = self.cost_usd

        duration_ms = self.duration_ms

        tokens_in = self.tokens_in

        tokens_out = self.tokens_out

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if cost_usd is not UNSET:
            field_dict["cost_usd"] = cost_usd
        if duration_ms is not UNSET:
            field_dict["duration_ms"] = duration_ms
        if tokens_in is not UNSET:
            field_dict["tokens_in"] = tokens_in
        if tokens_out is not UNSET:
            field_dict["tokens_out"] = tokens_out

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        cost_usd = d.pop("cost_usd", UNSET)

        duration_ms = d.pop("duration_ms", UNSET)

        tokens_in = d.pop("tokens_in", UNSET)

        tokens_out = d.pop("tokens_out", UNSET)

        plan_cost_out = cls(
            cost_usd=cost_usd,
            duration_ms=duration_ms,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
        )

        plan_cost_out.additional_properties = d
        return plan_cost_out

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
