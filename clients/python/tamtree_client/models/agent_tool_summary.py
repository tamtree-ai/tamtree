from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="AgentToolSummary")


@_attrs_define
class AgentToolSummary:
    """
    Attributes:
        description (str):
        id (str):
        kind (str):
        mcp_server_id (Union[None, str]):
        mcp_server_name (Union[None, str]):
        name (str):
        review_status (str):
        side_effecting (bool):
        allow_autonomous (Union[Unset, bool]):  Default: False.
    """

    description: str
    id: str
    kind: str
    mcp_server_id: Union[None, str]
    mcp_server_name: Union[None, str]
    name: str
    review_status: str
    side_effecting: bool
    allow_autonomous: Union[Unset, bool] = False
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        description = self.description

        id = self.id

        kind = self.kind

        mcp_server_id: Union[None, str]
        mcp_server_id = self.mcp_server_id

        mcp_server_name: Union[None, str]
        mcp_server_name = self.mcp_server_name

        name = self.name

        review_status = self.review_status

        side_effecting = self.side_effecting

        allow_autonomous = self.allow_autonomous

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "description": description,
                "id": id,
                "kind": kind,
                "mcp_server_id": mcp_server_id,
                "mcp_server_name": mcp_server_name,
                "name": name,
                "review_status": review_status,
                "side_effecting": side_effecting,
            }
        )
        if allow_autonomous is not UNSET:
            field_dict["allow_autonomous"] = allow_autonomous

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        description = d.pop("description")

        id = d.pop("id")

        kind = d.pop("kind")

        def _parse_mcp_server_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        mcp_server_id = _parse_mcp_server_id(d.pop("mcp_server_id"))

        def _parse_mcp_server_name(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        mcp_server_name = _parse_mcp_server_name(d.pop("mcp_server_name"))

        name = d.pop("name")

        review_status = d.pop("review_status")

        side_effecting = d.pop("side_effecting")

        allow_autonomous = d.pop("allow_autonomous", UNSET)

        agent_tool_summary = cls(
            description=description,
            id=id,
            kind=kind,
            mcp_server_id=mcp_server_id,
            mcp_server_name=mcp_server_name,
            name=name,
            review_status=review_status,
            side_effecting=side_effecting,
            allow_autonomous=allow_autonomous,
        )

        agent_tool_summary.additional_properties = d
        return agent_tool_summary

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
