import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..models.store_health_out_breaker import StoreHealthOutBreaker
from ..types import UNSET, Unset

T = TypeVar("T", bound="StoreHealthOut")


@_attrs_define
class StoreHealthOut:
    """
    Attributes:
        breaker (StoreHealthOutBreaker):
        checked_at (datetime.datetime):
        ok (Union[None, bool]):
        cached (Union[Unset, bool]):  Default: False.
        detail (Union[Unset, str]):  Default: ''.
        latency_ms (Union[None, Unset, float]):
    """

    breaker: StoreHealthOutBreaker
    checked_at: datetime.datetime
    ok: Union[None, bool]
    cached: Union[Unset, bool] = False
    detail: Union[Unset, str] = ""
    latency_ms: Union[None, Unset, float] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        breaker = self.breaker.value

        checked_at = self.checked_at.isoformat()

        ok: Union[None, bool]
        ok = self.ok

        cached = self.cached

        detail = self.detail

        latency_ms: Union[None, Unset, float]
        if isinstance(self.latency_ms, Unset):
            latency_ms = UNSET
        else:
            latency_ms = self.latency_ms

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "breaker": breaker,
                "checked_at": checked_at,
                "ok": ok,
            }
        )
        if cached is not UNSET:
            field_dict["cached"] = cached
        if detail is not UNSET:
            field_dict["detail"] = detail
        if latency_ms is not UNSET:
            field_dict["latency_ms"] = latency_ms

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        breaker = StoreHealthOutBreaker(d.pop("breaker"))

        checked_at = isoparse(d.pop("checked_at"))

        def _parse_ok(data: object) -> Union[None, bool]:
            if data is None:
                return data
            return cast(Union[None, bool], data)

        ok = _parse_ok(d.pop("ok"))

        cached = d.pop("cached", UNSET)

        detail = d.pop("detail", UNSET)

        def _parse_latency_ms(data: object) -> Union[None, Unset, float]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, float], data)

        latency_ms = _parse_latency_ms(d.pop("latency_ms", UNSET))

        store_health_out = cls(
            breaker=breaker,
            checked_at=checked_at,
            ok=ok,
            cached=cached,
            detail=detail,
            latency_ms=latency_ms,
        )

        store_health_out.additional_properties = d
        return store_health_out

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
