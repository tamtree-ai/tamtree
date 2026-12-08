from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.checklist_item_out import ChecklistItemOut
    from ..models.import_response_agents import ImportResponseAgents
    from ..models.import_response_assets import ImportResponseAssets
    from ..models.import_response_eval_suites import ImportResponseEvalSuites
    from ..models.import_response_flows import ImportResponseFlows
    from ..models.import_response_knowledge_bases import ImportResponseKnowledgeBases
    from ..models.import_response_personas import ImportResponsePersonas
    from ..models.import_response_policies import ImportResponsePolicies
    from ..models.import_response_skills import ImportResponseSkills
    from ..models.import_response_test_cases import ImportResponseTestCases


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
        assets (Union[Unset, ImportResponseAssets]):
        checklist (Union[Unset, list['ChecklistItemOut']]):
        eval_suites (Union[Unset, ImportResponseEvalSuites]):
        test_cases (Union[Unset, ImportResponseTestCases]):
        updated (Union[Unset, list[str]]):
    """

    agents: "ImportResponseAgents"
    flows: "ImportResponseFlows"
    install_id: str
    knowledge_bases: "ImportResponseKnowledgeBases"
    personas: "ImportResponsePersonas"
    policies: "ImportResponsePolicies"
    skills: "ImportResponseSkills"
    assets: Union[Unset, "ImportResponseAssets"] = UNSET
    checklist: Union[Unset, list["ChecklistItemOut"]] = UNSET
    eval_suites: Union[Unset, "ImportResponseEvalSuites"] = UNSET
    test_cases: Union[Unset, "ImportResponseTestCases"] = UNSET
    updated: Union[Unset, list[str]] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        agents = self.agents.to_dict()

        flows = self.flows.to_dict()

        install_id = self.install_id

        knowledge_bases = self.knowledge_bases.to_dict()

        personas = self.personas.to_dict()

        policies = self.policies.to_dict()

        skills = self.skills.to_dict()

        assets: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.assets, Unset):
            assets = self.assets.to_dict()

        checklist: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.checklist, Unset):
            checklist = []
            for checklist_item_data in self.checklist:
                checklist_item = checklist_item_data.to_dict()
                checklist.append(checklist_item)

        eval_suites: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.eval_suites, Unset):
            eval_suites = self.eval_suites.to_dict()

        test_cases: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.test_cases, Unset):
            test_cases = self.test_cases.to_dict()

        updated: Union[Unset, list[str]] = UNSET
        if not isinstance(self.updated, Unset):
            updated = self.updated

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
        if assets is not UNSET:
            field_dict["assets"] = assets
        if checklist is not UNSET:
            field_dict["checklist"] = checklist
        if eval_suites is not UNSET:
            field_dict["eval_suites"] = eval_suites
        if test_cases is not UNSET:
            field_dict["test_cases"] = test_cases
        if updated is not UNSET:
            field_dict["updated"] = updated

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.checklist_item_out import ChecklistItemOut
        from ..models.import_response_agents import ImportResponseAgents
        from ..models.import_response_assets import ImportResponseAssets
        from ..models.import_response_eval_suites import ImportResponseEvalSuites
        from ..models.import_response_flows import ImportResponseFlows
        from ..models.import_response_knowledge_bases import ImportResponseKnowledgeBases
        from ..models.import_response_personas import ImportResponsePersonas
        from ..models.import_response_policies import ImportResponsePolicies
        from ..models.import_response_skills import ImportResponseSkills
        from ..models.import_response_test_cases import ImportResponseTestCases

        d = dict(src_dict)
        agents = ImportResponseAgents.from_dict(d.pop("agents"))

        flows = ImportResponseFlows.from_dict(d.pop("flows"))

        install_id = d.pop("install_id")

        knowledge_bases = ImportResponseKnowledgeBases.from_dict(d.pop("knowledge_bases"))

        personas = ImportResponsePersonas.from_dict(d.pop("personas"))

        policies = ImportResponsePolicies.from_dict(d.pop("policies"))

        skills = ImportResponseSkills.from_dict(d.pop("skills"))

        _assets = d.pop("assets", UNSET)
        assets: Union[Unset, ImportResponseAssets]
        if isinstance(_assets, Unset):
            assets = UNSET
        else:
            assets = ImportResponseAssets.from_dict(_assets)

        checklist = []
        _checklist = d.pop("checklist", UNSET)
        for checklist_item_data in _checklist or []:
            checklist_item = ChecklistItemOut.from_dict(checklist_item_data)

            checklist.append(checklist_item)

        _eval_suites = d.pop("eval_suites", UNSET)
        eval_suites: Union[Unset, ImportResponseEvalSuites]
        if isinstance(_eval_suites, Unset):
            eval_suites = UNSET
        else:
            eval_suites = ImportResponseEvalSuites.from_dict(_eval_suites)

        _test_cases = d.pop("test_cases", UNSET)
        test_cases: Union[Unset, ImportResponseTestCases]
        if isinstance(_test_cases, Unset):
            test_cases = UNSET
        else:
            test_cases = ImportResponseTestCases.from_dict(_test_cases)

        updated = cast(list[str], d.pop("updated", UNSET))

        import_response = cls(
            agents=agents,
            flows=flows,
            install_id=install_id,
            knowledge_bases=knowledge_bases,
            personas=personas,
            policies=policies,
            skills=skills,
            assets=assets,
            checklist=checklist,
            eval_suites=eval_suites,
            test_cases=test_cases,
            updated=updated,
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
