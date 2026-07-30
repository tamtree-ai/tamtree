from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.agent_rollup_entry import AgentRollupEntry
    from ..models.agent_rollup_totals import AgentRollupTotals


T = TypeVar("T", bound="AgentRollup")


@_attrs_define
class AgentRollup:
    """
    Attributes:
        agents (list['AgentRollupEntry']):
        totals (AgentRollupTotals):
        window_days (int):
    """

    agents: list["AgentRollupEntry"]
    totals: "AgentRollupTotals"
    window_days: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        agents = []
        for agents_item_data in self.agents:
            agents_item = agents_item_data.to_dict()
            agents.append(agents_item)

        totals = self.totals.to_dict()

        window_days = self.window_days

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "agents": agents,
                "totals": totals,
                "window_days": window_days,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.agent_rollup_entry import AgentRollupEntry
        from ..models.agent_rollup_totals import AgentRollupTotals

        d = dict(src_dict)
        agents = []
        _agents = d.pop("agents")
        for agents_item_data in _agents:
            agents_item = AgentRollupEntry.from_dict(agents_item_data)

            agents.append(agents_item)

        totals = AgentRollupTotals.from_dict(d.pop("totals"))

        window_days = d.pop("window_days")

        agent_rollup = cls(
            agents=agents,
            totals=totals,
            window_days=window_days,
        )

        agent_rollup.additional_properties = d
        return agent_rollup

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
