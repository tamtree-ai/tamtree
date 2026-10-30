from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="BudgetIn")


@_attrs_define
class BudgetIn:
    """
    Attributes:
        monthly_limit_usd (float):
        enabled (Union[Unset, bool]):  Default: True.
        warn_threshold_pct (Union[None, Unset, int]):
    """

    monthly_limit_usd: float
    enabled: Union[Unset, bool] = True
    warn_threshold_pct: Union[None, Unset, int] = UNSET

    def to_dict(self) -> dict[str, Any]:
        monthly_limit_usd = self.monthly_limit_usd

        enabled = self.enabled

        warn_threshold_pct: Union[None, Unset, int]
        if isinstance(self.warn_threshold_pct, Unset):
            warn_threshold_pct = UNSET
        else:
            warn_threshold_pct = self.warn_threshold_pct

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "monthly_limit_usd": monthly_limit_usd,
            }
        )
        if enabled is not UNSET:
            field_dict["enabled"] = enabled
        if warn_threshold_pct is not UNSET:
            field_dict["warn_threshold_pct"] = warn_threshold_pct

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        monthly_limit_usd = d.pop("monthly_limit_usd")

        enabled = d.pop("enabled", UNSET)

        def _parse_warn_threshold_pct(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        warn_threshold_pct = _parse_warn_threshold_pct(d.pop("warn_threshold_pct", UNSET))

        budget_in = cls(
            monthly_limit_usd=monthly_limit_usd,
            enabled=enabled,
            warn_threshold_pct=warn_threshold_pct,
        )

        return budget_in
