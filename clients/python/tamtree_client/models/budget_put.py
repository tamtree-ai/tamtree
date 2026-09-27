from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="BudgetPut")


@_attrs_define
class BudgetPut:
    """
    Attributes:
        monthly_limit_usd (Union[float, str]):
        enabled (Union[Unset, bool]):  Default: True.
        unpriced_block_count (Union[None, Unset, int]):
        warn_threshold_pct (Union[None, Unset, int]):
    """

    monthly_limit_usd: Union[float, str]
    enabled: Union[Unset, bool] = True
    unpriced_block_count: Union[None, Unset, int] = UNSET
    warn_threshold_pct: Union[None, Unset, int] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        monthly_limit_usd: Union[float, str]
        monthly_limit_usd = self.monthly_limit_usd

        enabled = self.enabled

        unpriced_block_count: Union[None, Unset, int]
        if isinstance(self.unpriced_block_count, Unset):
            unpriced_block_count = UNSET
        else:
            unpriced_block_count = self.unpriced_block_count

        warn_threshold_pct: Union[None, Unset, int]
        if isinstance(self.warn_threshold_pct, Unset):
            warn_threshold_pct = UNSET
        else:
            warn_threshold_pct = self.warn_threshold_pct

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "monthly_limit_usd": monthly_limit_usd,
            }
        )
        if enabled is not UNSET:
            field_dict["enabled"] = enabled
        if unpriced_block_count is not UNSET:
            field_dict["unpriced_block_count"] = unpriced_block_count
        if warn_threshold_pct is not UNSET:
            field_dict["warn_threshold_pct"] = warn_threshold_pct

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)

        def _parse_monthly_limit_usd(data: object) -> Union[float, str]:
            return cast(Union[float, str], data)

        monthly_limit_usd = _parse_monthly_limit_usd(d.pop("monthly_limit_usd"))

        enabled = d.pop("enabled", UNSET)

        def _parse_unpriced_block_count(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        unpriced_block_count = _parse_unpriced_block_count(d.pop("unpriced_block_count", UNSET))

        def _parse_warn_threshold_pct(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        warn_threshold_pct = _parse_warn_threshold_pct(d.pop("warn_threshold_pct", UNSET))

        budget_put = cls(
            monthly_limit_usd=monthly_limit_usd,
            enabled=enabled,
            unpriced_block_count=unpriced_block_count,
            warn_threshold_pct=warn_threshold_pct,
        )

        budget_put.additional_properties = d
        return budget_put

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
