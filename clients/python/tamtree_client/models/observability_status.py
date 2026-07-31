from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.observability_status_capture import ObservabilityStatusCapture
    from ..models.observability_status_metrics import ObservabilityStatusMetrics
    from ..models.trace_export_status import TraceExportStatus


T = TypeVar("T", bound="ObservabilityStatus")


@_attrs_define
class ObservabilityStatus:
    """
    Attributes:
        capture (ObservabilityStatusCapture):
        metrics (ObservabilityStatusMetrics):
        traces (TraceExportStatus): What this process's export pipeline is doing. Process-local on purpose —
            the operator's real question is "is *this* process reaching the collector?".
    """

    capture: "ObservabilityStatusCapture"
    metrics: "ObservabilityStatusMetrics"
    traces: "TraceExportStatus"
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        capture = self.capture.to_dict()

        metrics = self.metrics.to_dict()

        traces = self.traces.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "capture": capture,
                "metrics": metrics,
                "traces": traces,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.observability_status_capture import ObservabilityStatusCapture
        from ..models.observability_status_metrics import ObservabilityStatusMetrics
        from ..models.trace_export_status import TraceExportStatus

        d = dict(src_dict)
        capture = ObservabilityStatusCapture.from_dict(d.pop("capture"))

        metrics = ObservabilityStatusMetrics.from_dict(d.pop("metrics"))

        traces = TraceExportStatus.from_dict(d.pop("traces"))

        observability_status = cls(
            capture=capture,
            metrics=metrics,
            traces=traces,
        )

        observability_status.additional_properties = d
        return observability_status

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
