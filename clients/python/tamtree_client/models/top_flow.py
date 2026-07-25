from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="TopFlow")


@_attrs_define
class TopFlow:
    """
    Attributes:
        avg_duration_ms (Union[None, int]):
        cost_usd (float):
        failed (int):
        flow_id (str):
        name (str):
        runs (int):
    """

    avg_duration_ms: Union[None, int]
    cost_usd: float
    failed: int
    flow_id: str
    name: str
    runs: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        avg_duration_ms: Union[None, int]
        avg_duration_ms = self.avg_duration_ms

        cost_usd = self.cost_usd

        failed = self.failed

        flow_id = self.flow_id

        name = self.name

        runs = self.runs

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "avg_duration_ms": avg_duration_ms,
                "cost_usd": cost_usd,
                "failed": failed,
                "flow_id": flow_id,
                "name": name,
                "runs": runs,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)

        def _parse_avg_duration_ms(data: object) -> Union[None, int]:
            if data is None:
                return data
            return cast(Union[None, int], data)

        avg_duration_ms = _parse_avg_duration_ms(d.pop("avg_duration_ms"))

        cost_usd = d.pop("cost_usd")

        failed = d.pop("failed")

        flow_id = d.pop("flow_id")

        name = d.pop("name")

        runs = d.pop("runs")

        top_flow = cls(
            avg_duration_ms=avg_duration_ms,
            cost_usd=cost_usd,
            failed=failed,
            flow_id=flow_id,
            name=name,
            runs=runs,
        )

        top_flow.additional_properties = d
        return top_flow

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
