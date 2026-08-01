from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="McpServerRollupTotals")


@_attrs_define
class McpServerRollupTotals:
    """
    Attributes:
        calls (int):
        needs_review_total (int):
        servers_attention (int):
        servers_healthy (int):
        servers_total (int):
        tools_total (int):
    """

    calls: int
    needs_review_total: int
    servers_attention: int
    servers_healthy: int
    servers_total: int
    tools_total: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        calls = self.calls

        needs_review_total = self.needs_review_total

        servers_attention = self.servers_attention

        servers_healthy = self.servers_healthy

        servers_total = self.servers_total

        tools_total = self.tools_total

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "calls": calls,
                "needs_review_total": needs_review_total,
                "servers_attention": servers_attention,
                "servers_healthy": servers_healthy,
                "servers_total": servers_total,
                "tools_total": tools_total,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        calls = d.pop("calls")

        needs_review_total = d.pop("needs_review_total")

        servers_attention = d.pop("servers_attention")

        servers_healthy = d.pop("servers_healthy")

        servers_total = d.pop("servers_total")

        tools_total = d.pop("tools_total")

        mcp_server_rollup_totals = cls(
            calls=calls,
            needs_review_total=needs_review_total,
            servers_attention=servers_attention,
            servers_healthy=servers_healthy,
            servers_total=servers_total,
            tools_total=tools_total,
        )

        mcp_server_rollup_totals.additional_properties = d
        return mcp_server_rollup_totals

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
