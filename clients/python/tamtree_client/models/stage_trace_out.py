from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.stage_trace_out_detail import StageTraceOutDetail


T = TypeVar("T", bound="StageTraceOut")


@_attrs_define
class StageTraceOut:
    """
    Attributes:
        detail (StageTraceOutDetail):
        duration_ms (float):
        input_count (int):
        name (str):
        output_count (int):
    """

    detail: "StageTraceOutDetail"
    duration_ms: float
    input_count: int
    name: str
    output_count: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        detail = self.detail.to_dict()

        duration_ms = self.duration_ms

        input_count = self.input_count

        name = self.name

        output_count = self.output_count

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "detail": detail,
                "duration_ms": duration_ms,
                "input_count": input_count,
                "name": name,
                "output_count": output_count,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.stage_trace_out_detail import StageTraceOutDetail

        d = dict(src_dict)
        detail = StageTraceOutDetail.from_dict(d.pop("detail"))

        duration_ms = d.pop("duration_ms")

        input_count = d.pop("input_count")

        name = d.pop("name")

        output_count = d.pop("output_count")

        stage_trace_out = cls(
            detail=detail,
            duration_ms=duration_ms,
            input_count=input_count,
            name=name,
            output_count=output_count,
        )

        stage_trace_out.additional_properties = d
        return stage_trace_out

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
