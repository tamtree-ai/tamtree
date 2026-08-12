from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.import_response_agents import ImportResponseAgents
    from ..models.import_response_flows import ImportResponseFlows
    from ..models.import_response_knowledge_bases import ImportResponseKnowledgeBases
    from ..models.import_response_personas import ImportResponsePersonas
    from ..models.import_response_policies import ImportResponsePolicies
    from ..models.import_response_skills import ImportResponseSkills


T = TypeVar("T", bound="ImportResponse")


@_attrs_define
class ImportResponse:
    """
    Attributes:
        agents (ImportResponseAgents):
        flows (ImportResponseFlows):
        install_id (str):
        knowledge_bases (ImportResponseKnowledgeBases):
        personas (ImportResponsePersonas):
        policies (ImportResponsePolicies):
        skills (ImportResponseSkills):
    """

    agents: "ImportResponseAgents"
    flows: "ImportResponseFlows"
    install_id: str
    knowledge_bases: "ImportResponseKnowledgeBases"
    personas: "ImportResponsePersonas"
    policies: "ImportResponsePolicies"
    skills: "ImportResponseSkills"
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        agents = self.agents.to_dict()

        flows = self.flows.to_dict()

        install_id = self.install_id

        knowledge_bases = self.knowledge_bases.to_dict()

        personas = self.personas.to_dict()

        policies = self.policies.to_dict()

        skills = self.skills.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "agents": agents,
                "flows": flows,
                "install_id": install_id,
                "knowledge_bases": knowledge_bases,
                "personas": personas,
                "policies": policies,
                "skills": skills,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.import_response_agents import ImportResponseAgents
        from ..models.import_response_flows import ImportResponseFlows
        from ..models.import_response_knowledge_bases import ImportResponseKnowledgeBases
        from ..models.import_response_personas import ImportResponsePersonas
        from ..models.import_response_policies import ImportResponsePolicies
        from ..models.import_response_skills import ImportResponseSkills

        d = dict(src_dict)
        agents = ImportResponseAgents.from_dict(d.pop("agents"))

        flows = ImportResponseFlows.from_dict(d.pop("flows"))

        install_id = d.pop("install_id")

        knowledge_bases = ImportResponseKnowledgeBases.from_dict(d.pop("knowledge_bases"))

        personas = ImportResponsePersonas.from_dict(d.pop("personas"))

        policies = ImportResponsePolicies.from_dict(d.pop("policies"))

        skills = ImportResponseSkills.from_dict(d.pop("skills"))

        import_response = cls(
            agents=agents,
            flows=flows,
            install_id=install_id,
            knowledge_bases=knowledge_bases,
            personas=personas,
            policies=policies,
            skills=skills,
        )

        import_response.additional_properties = d
        return import_response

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
