import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

T = TypeVar("T", bound="McpServerRollupItem")


@_attrs_define
class McpServerRollupItem:
    """
    Attributes:
        agents_using (int):
        calls (int):
        calls_by_day (list[int]):
        last_call_at (Union[None, datetime.datetime]):
        needs_review_count (int):
        server_id (str):
        side_effecting_count (int):
        tool_count (int):
    """

    agents_using: int
    calls: int
    calls_by_day: list[int]
    last_call_at: Union[None, datetime.datetime]
    needs_review_count: int
    server_id: str
    side_effecting_count: int
    tool_count: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        agents_using = self.agents_using

        calls = self.calls

        calls_by_day = self.calls_by_day

        last_call_at: Union[None, str]
        if isinstance(self.last_call_at, datetime.datetime):
            last_call_at = self.last_call_at.isoformat()
        else:
            last_call_at = self.last_call_at

        needs_review_count = self.needs_review_count

        server_id = self.server_id

        side_effecting_count = self.side_effecting_count

        tool_count = self.tool_count

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "agents_using": agents_using,
                "calls": calls,
                "calls_by_day": calls_by_day,
                "last_call_at": last_call_at,
                "needs_review_count": needs_review_count,
                "server_id": server_id,
                "side_effecting_count": side_effecting_count,
                "tool_count": tool_count,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        agents_using = d.pop("agents_using")

        calls = d.pop("calls")

        calls_by_day = cast(list[int], d.pop("calls_by_day"))

        def _parse_last_call_at(data: object) -> Union[None, datetime.datetime]:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                last_call_at_type_0 = isoparse(data)

                return last_call_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, datetime.datetime], data)

        last_call_at = _parse_last_call_at(d.pop("last_call_at"))

        needs_review_count = d.pop("needs_review_count")

        server_id = d.pop("server_id")

        side_effecting_count = d.pop("side_effecting_count")

        tool_count = d.pop("tool_count")

        mcp_server_rollup_item = cls(
            agents_using=agents_using,
            calls=calls,
            calls_by_day=calls_by_day,
            last_call_at=last_call_at,
            needs_review_count=needs_review_count,
            server_id=server_id,
            side_effecting_count=side_effecting_count,
            tool_count=tool_count,
        )

        mcp_server_rollup_item.additional_properties = d
        return mcp_server_rollup_item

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
