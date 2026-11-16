from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="AgentDriftOut")


@_attrs_define
class AgentDriftOut:
    """CE20: one agent the live version pinned that has moved on since.

    Attributes:
        agent_id (str):
        agent_name (str):
        current_version (int):
        member_index (Union[None, int]):
        node_id (str):
        pinned_version (int):
        place (str):
    """

    agent_id: str
    agent_name: str
    current_version: int
    member_index: Union[None, int]
    node_id: str
    pinned_version: int
    place: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        agent_id = self.agent_id

        agent_name = self.agent_name

        current_version = self.current_version

        member_index: Union[None, int]
        member_index = self.member_index

        node_id = self.node_id

        pinned_version = self.pinned_version

        place = self.place

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "agent_id": agent_id,
                "agent_name": agent_name,
                "current_version": current_version,
                "member_index": member_index,
                "node_id": node_id,
                "pinned_version": pinned_version,
                "place": place,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        agent_id = d.pop("agent_id")

        agent_name = d.pop("agent_name")

        current_version = d.pop("current_version")

        def _parse_member_index(data: object) -> Union[None, int]:
            if data is None:
                return data
            return cast(Union[None, int], data)

        member_index = _parse_member_index(d.pop("member_index"))

        node_id = d.pop("node_id")

        pinned_version = d.pop("pinned_version")

        place = d.pop("place")

        agent_drift_out = cls(
            agent_id=agent_id,
            agent_name=agent_name,
            current_version=current_version,
            member_index=member_index,
            node_id=node_id,
            pinned_version=pinned_version,
            place=place,
        )

        agent_drift_out.additional_properties = d
        return agent_drift_out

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
