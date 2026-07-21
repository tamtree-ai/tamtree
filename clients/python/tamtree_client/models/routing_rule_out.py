import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

T = TypeVar("T", bound="RoutingRuleOut")


@_attrs_define
class RoutingRuleOut:
    """
    Attributes:
        profile_names (list[str]):
        tier (str):
        updated_at (datetime.datetime):
    """

    profile_names: list[str]
    tier: str
    updated_at: datetime.datetime
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        profile_names = self.profile_names

        tier = self.tier

        updated_at = self.updated_at.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "profile_names": profile_names,
                "tier": tier,
                "updated_at": updated_at,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        profile_names = cast(list[str], d.pop("profile_names"))

        tier = d.pop("tier")

        updated_at = isoparse(d.pop("updated_at"))

        routing_rule_out = cls(
            profile_names=profile_names,
            tier=tier,
            updated_at=updated_at,
        )

        routing_rule_out.additional_properties = d
        return routing_rule_out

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
