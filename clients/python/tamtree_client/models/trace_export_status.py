from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="TraceExportStatus")


@_attrs_define
class TraceExportStatus:
    """What this process's export pipeline is doing. Process-local on purpose —
    the operator's real question is "is *this* process reaching the collector?".

        Attributes:
            content_enabled (bool):
            endpoint_host (str):
            exporter (str):
            last_error (Union[None, str]):
            last_export_at (Union[None, float]):
            last_ok (Union[None, bool]):
            spans_exported (int):
    """

    content_enabled: bool
    endpoint_host: str
    exporter: str
    last_error: Union[None, str]
    last_export_at: Union[None, float]
    last_ok: Union[None, bool]
    spans_exported: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        content_enabled = self.content_enabled

        endpoint_host = self.endpoint_host

        exporter = self.exporter

        last_error: Union[None, str]
        last_error = self.last_error

        last_export_at: Union[None, float]
        last_export_at = self.last_export_at

        last_ok: Union[None, bool]
        last_ok = self.last_ok

        spans_exported = self.spans_exported

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "content_enabled": content_enabled,
                "endpoint_host": endpoint_host,
                "exporter": exporter,
                "last_error": last_error,
                "last_export_at": last_export_at,
                "last_ok": last_ok,
                "spans_exported": spans_exported,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        content_enabled = d.pop("content_enabled")

        endpoint_host = d.pop("endpoint_host")

        exporter = d.pop("exporter")

        def _parse_last_error(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        last_error = _parse_last_error(d.pop("last_error"))

        def _parse_last_export_at(data: object) -> Union[None, float]:
            if data is None:
                return data
            return cast(Union[None, float], data)

        last_export_at = _parse_last_export_at(d.pop("last_export_at"))

        def _parse_last_ok(data: object) -> Union[None, bool]:
            if data is None:
                return data
            return cast(Union[None, bool], data)

        last_ok = _parse_last_ok(d.pop("last_ok"))

        spans_exported = d.pop("spans_exported")

        trace_export_status = cls(
            content_enabled=content_enabled,
            endpoint_host=endpoint_host,
            exporter=exporter,
            last_error=last_error,
            last_export_at=last_export_at,
            last_ok=last_ok,
            spans_exported=spans_exported,
        )

        trace_export_status.additional_properties = d
        return trace_export_status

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
