from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="ConnectorHealthOut")


@_attrs_define
class ConnectorHealthOut:
    """What *this* process's queue for one connector last did.

    Process-local, exactly like the operator's `export_status` — the useful
    question is "is this destination reachable from here", and aggregating
    across replicas would answer a different one badly.

        Attributes:
            endpoint_host (str):
            export_content (bool):
            id (str):
            last_error (Union[None, str]):
            last_export_at (Union[None, float]):
            last_ok (Union[None, bool]):
            name (str):
            preset (str):
            spans_exported (int):
    """

    endpoint_host: str
    export_content: bool
    id: str
    last_error: Union[None, str]
    last_export_at: Union[None, float]
    last_ok: Union[None, bool]
    name: str
    preset: str
    spans_exported: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        endpoint_host = self.endpoint_host

        export_content = self.export_content

        id = self.id

        last_error: Union[None, str]
        last_error = self.last_error

        last_export_at: Union[None, float]
        last_export_at = self.last_export_at

        last_ok: Union[None, bool]
        last_ok = self.last_ok

        name = self.name

        preset = self.preset

        spans_exported = self.spans_exported

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "endpoint_host": endpoint_host,
                "export_content": export_content,
                "id": id,
                "last_error": last_error,
                "last_export_at": last_export_at,
                "last_ok": last_ok,
                "name": name,
                "preset": preset,
                "spans_exported": spans_exported,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        endpoint_host = d.pop("endpoint_host")

        export_content = d.pop("export_content")

        id = d.pop("id")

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

        name = d.pop("name")

        preset = d.pop("preset")

        spans_exported = d.pop("spans_exported")

        connector_health_out = cls(
            endpoint_host=endpoint_host,
            export_content=export_content,
            id=id,
            last_error=last_error,
            last_export_at=last_export_at,
            last_ok=last_ok,
            name=name,
            preset=preset,
            spans_exported=spans_exported,
        )

        connector_health_out.additional_properties = d
        return connector_health_out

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
