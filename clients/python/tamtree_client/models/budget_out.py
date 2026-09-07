import datetime
from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

T = TypeVar("T", bound="BudgetOut")


@_attrs_define
class BudgetOut:
    """
    Attributes:
        created_at (datetime.datetime):
        enabled (bool):
        monthly_limit_usd (str):
        unpriced_block_count (int):
        updated_at (datetime.datetime):
        warn_threshold_pct (int):
    """

    created_at: datetime.datetime
    enabled: bool
    monthly_limit_usd: str
    unpriced_block_count: int
    updated_at: datetime.datetime
    warn_threshold_pct: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        created_at = self.created_at.isoformat()

        enabled = self.enabled

        monthly_limit_usd = self.monthly_limit_usd

        unpriced_block_count = self.unpriced_block_count

        updated_at = self.updated_at.isoformat()

        warn_threshold_pct = self.warn_threshold_pct

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "created_at": created_at,
                "enabled": enabled,
                "monthly_limit_usd": monthly_limit_usd,
                "unpriced_block_count": unpriced_block_count,
                "updated_at": updated_at,
                "warn_threshold_pct": warn_threshold_pct,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        created_at = isoparse(d.pop("created_at"))

        enabled = d.pop("enabled")

        monthly_limit_usd = d.pop("monthly_limit_usd")

        unpriced_block_count = d.pop("unpriced_block_count")

        updated_at = isoparse(d.pop("updated_at"))

        warn_threshold_pct = d.pop("warn_threshold_pct")

        budget_out = cls(
            created_at=created_at,
            enabled=enabled,
            monthly_limit_usd=monthly_limit_usd,
            unpriced_block_count=unpriced_block_count,
            updated_at=updated_at,
            warn_threshold_pct=warn_threshold_pct,
        )

        budget_out.additional_properties = d
        return budget_out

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
