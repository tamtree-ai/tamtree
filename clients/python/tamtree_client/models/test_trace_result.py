from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="TestTraceResult")


@_attrs_define
class TestTraceResult:
    """`sent` is whether a span was pushed at all; `ok` whether the exporter
    accepted it. Nothing configured is `sent=false, reason="not_configured"`
    with HTTP 200 — that is the intended default, not an error (D7).

        Attributes:
            sent (bool):
            error (Union[None, Unset, str]):
            ok (Union[None, Unset, bool]):
            reason (Union[None, Unset, str]):
    """

    sent: bool
    error: Union[None, Unset, str] = UNSET
    ok: Union[None, Unset, bool] = UNSET
    reason: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        sent = self.sent

        error: Union[None, Unset, str]
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        ok: Union[None, Unset, bool]
        if isinstance(self.ok, Unset):
            ok = UNSET
        else:
            ok = self.ok

        reason: Union[None, Unset, str]
        if isinstance(self.reason, Unset):
            reason = UNSET
        else:
            reason = self.reason

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "sent": sent,
            }
        )
        if error is not UNSET:
            field_dict["error"] = error
        if ok is not UNSET:
            field_dict["ok"] = ok
        if reason is not UNSET:
            field_dict["reason"] = reason

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        sent = d.pop("sent")

        def _parse_error(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        error = _parse_error(d.pop("error", UNSET))

        def _parse_ok(data: object) -> Union[None, Unset, bool]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, bool], data)

        ok = _parse_ok(d.pop("ok", UNSET))

        def _parse_reason(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        reason = _parse_reason(d.pop("reason", UNSET))

        test_trace_result = cls(
            sent=sent,
            error=error,
            ok=ok,
            reason=reason,
        )

        test_trace_result.additional_properties = d
        return test_trace_result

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
