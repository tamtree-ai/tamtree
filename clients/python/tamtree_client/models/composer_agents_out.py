from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.flow_definition import FlowDefinition


T = TypeVar("T", bound="ComposerAgentsOut")


@_attrs_define
class ComposerAgentsOut:
    """The same definition with every `new_agent` record replaced by the
    `agent_id` of the agent created for it.

        Attributes:
            agent_ids (list[str]):
            definition (FlowDefinition):
    """

    agent_ids: list[str]
    definition: "FlowDefinition"
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        agent_ids = self.agent_ids

        definition = self.definition.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "agent_ids": agent_ids,
                "definition": definition,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.flow_definition import FlowDefinition

        d = dict(src_dict)
        agent_ids = cast(list[str], d.pop("agent_ids"))

        definition = FlowDefinition.from_dict(d.pop("definition"))

        composer_agents_out = cls(
            agent_ids=agent_ids,
            definition=definition,
        )

        composer_agents_out.additional_properties = d
        return composer_agents_out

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
