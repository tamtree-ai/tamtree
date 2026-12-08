from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="StepTestStepOut")


@_attrs_define
class StepTestStepOut:
    """An upstream step that ran first, in brief.

    Attributes:
        node_id (str):
        status (str):
        dry_run (Union[Unset, bool]):  Default: False.
        duration_ms (Union[Unset, int]):  Default: 0.
        error (Union[None, Unset, str]):
    """

    node_id: str
    status: str
    dry_run: Union[Unset, bool] = False
    duration_ms: Union[Unset, int] = 0
    error: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        node_id = self.node_id

        status = self.status

        dry_run = self.dry_run

        duration_ms = self.duration_ms

        error: Union[None, Unset, str]
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "node_id": node_id,
                "status": status,
            }
        )
        if dry_run is not UNSET:
            field_dict["dry_run"] = dry_run
        if duration_ms is not UNSET:
            field_dict["duration_ms"] = duration_ms
        if error is not UNSET:
            field_dict["error"] = error

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        node_id = d.pop("node_id")

        status = d.pop("status")

        dry_run = d.pop("dry_run", UNSET)

        duration_ms = d.pop("duration_ms", UNSET)

        def _parse_error(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        error = _parse_error(d.pop("error", UNSET))

        step_test_step_out = cls(
            node_id=node_id,
            status=status,
            dry_run=dry_run,
            duration_ms=duration_ms,
            error=error,
        )

        step_test_step_out.additional_properties = d
        return step_test_step_out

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
