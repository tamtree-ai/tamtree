import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.agent_knowledge_summary import AgentKnowledgeSummary
    from ..models.agent_skill_summary import AgentSkillSummary
    from ..models.agent_tool_summary import AgentToolSummary
    from ..models.builtin_tool_entry import BuiltinToolEntry


T = TypeVar("T", bound="AgentOut")


@_attrs_define
class AgentOut:
    """
    Attributes:
        allow_general_subagents (bool):
        created_at (datetime.datetime):
        description (Union[None, str]):
        id (str):
        instructions (str):
        knowledge_base_ids (list[str]):
        memory_mode (str):
        model_profile_id (Union[None, str]):
        model_profile_name (Union[None, str]):
        model_tier (Union[None, str]):
        name (str):
        persona_id (Union[None, str]):
        persona_name (Union[None, str]):
        policy_ids (list[str]):
        skill_version_ids (list[str]):
        tool_ids (list[str]):
        updated_at (datetime.datetime):
        version (int):
        builtin_tools (Union[Unset, list['BuiltinToolEntry']]):
        knowledge (Union[Unset, list['AgentKnowledgeSummary']]):
        skills (Union[Unset, list['AgentSkillSummary']]):
        tools (Union[Unset, list['AgentToolSummary']]):
    """

    allow_general_subagents: bool
    created_at: datetime.datetime
    description: Union[None, str]
    id: str
    instructions: str
    knowledge_base_ids: list[str]
    memory_mode: str
    model_profile_id: Union[None, str]
    model_profile_name: Union[None, str]
    model_tier: Union[None, str]
    name: str
    persona_id: Union[None, str]
    persona_name: Union[None, str]
    policy_ids: list[str]
    skill_version_ids: list[str]
    tool_ids: list[str]
    updated_at: datetime.datetime
    version: int
    builtin_tools: Union[Unset, list["BuiltinToolEntry"]] = UNSET
    knowledge: Union[Unset, list["AgentKnowledgeSummary"]] = UNSET
    skills: Union[Unset, list["AgentSkillSummary"]] = UNSET
    tools: Union[Unset, list["AgentToolSummary"]] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        allow_general_subagents = self.allow_general_subagents

        created_at = self.created_at.isoformat()

        description: Union[None, str]
        description = self.description

        id = self.id

        instructions = self.instructions

        knowledge_base_ids = self.knowledge_base_ids

        memory_mode = self.memory_mode

        model_profile_id: Union[None, str]
        model_profile_id = self.model_profile_id

        model_profile_name: Union[None, str]
        model_profile_name = self.model_profile_name

        model_tier: Union[None, str]
        model_tier = self.model_tier

        name = self.name

        persona_id: Union[None, str]
        persona_id = self.persona_id

        persona_name: Union[None, str]
        persona_name = self.persona_name

        policy_ids = self.policy_ids

        skill_version_ids = self.skill_version_ids

        tool_ids = self.tool_ids

        updated_at = self.updated_at.isoformat()

        version = self.version

        builtin_tools: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.builtin_tools, Unset):
            builtin_tools = []
            for builtin_tools_item_data in self.builtin_tools:
                builtin_tools_item = builtin_tools_item_data.to_dict()
                builtin_tools.append(builtin_tools_item)

        knowledge: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.knowledge, Unset):
            knowledge = []
            for knowledge_item_data in self.knowledge:
                knowledge_item = knowledge_item_data.to_dict()
                knowledge.append(knowledge_item)

        skills: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.skills, Unset):
            skills = []
            for skills_item_data in self.skills:
                skills_item = skills_item_data.to_dict()
                skills.append(skills_item)

        tools: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.tools, Unset):
            tools = []
            for tools_item_data in self.tools:
                tools_item = tools_item_data.to_dict()
                tools.append(tools_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "allow_general_subagents": allow_general_subagents,
                "created_at": created_at,
                "description": description,
                "id": id,
                "instructions": instructions,
                "knowledge_base_ids": knowledge_base_ids,
                "memory_mode": memory_mode,
                "model_profile_id": model_profile_id,
                "model_profile_name": model_profile_name,
                "model_tier": model_tier,
                "name": name,
                "persona_id": persona_id,
                "persona_name": persona_name,
                "policy_ids": policy_ids,
                "skill_version_ids": skill_version_ids,
                "tool_ids": tool_ids,
                "updated_at": updated_at,
                "version": version,
            }
        )
        if builtin_tools is not UNSET:
            field_dict["builtin_tools"] = builtin_tools
        if knowledge is not UNSET:
            field_dict["knowledge"] = knowledge
        if skills is not UNSET:
            field_dict["skills"] = skills
        if tools is not UNSET:
            field_dict["tools"] = tools

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.agent_knowledge_summary import AgentKnowledgeSummary
        from ..models.agent_skill_summary import AgentSkillSummary
        from ..models.agent_tool_summary import AgentToolSummary
        from ..models.builtin_tool_entry import BuiltinToolEntry

        d = dict(src_dict)
        allow_general_subagents = d.pop("allow_general_subagents")

        created_at = isoparse(d.pop("created_at"))

        def _parse_description(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        description = _parse_description(d.pop("description"))

        id = d.pop("id")

        instructions = d.pop("instructions")

        knowledge_base_ids = cast(list[str], d.pop("knowledge_base_ids"))

        memory_mode = d.pop("memory_mode")

        def _parse_model_profile_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        model_profile_id = _parse_model_profile_id(d.pop("model_profile_id"))

        def _parse_model_profile_name(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        model_profile_name = _parse_model_profile_name(d.pop("model_profile_name"))

        def _parse_model_tier(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        model_tier = _parse_model_tier(d.pop("model_tier"))

        name = d.pop("name")

        def _parse_persona_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        persona_id = _parse_persona_id(d.pop("persona_id"))

        def _parse_persona_name(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        persona_name = _parse_persona_name(d.pop("persona_name"))

        policy_ids = cast(list[str], d.pop("policy_ids"))

        skill_version_ids = cast(list[str], d.pop("skill_version_ids"))

        tool_ids = cast(list[str], d.pop("tool_ids"))

        updated_at = isoparse(d.pop("updated_at"))

        version = d.pop("version")

        builtin_tools = []
        _builtin_tools = d.pop("builtin_tools", UNSET)
        for builtin_tools_item_data in _builtin_tools or []:
            builtin_tools_item = BuiltinToolEntry.from_dict(builtin_tools_item_data)

            builtin_tools.append(builtin_tools_item)

        knowledge = []
        _knowledge = d.pop("knowledge", UNSET)
        for knowledge_item_data in _knowledge or []:
            knowledge_item = AgentKnowledgeSummary.from_dict(knowledge_item_data)

            knowledge.append(knowledge_item)

        skills = []
        _skills = d.pop("skills", UNSET)
        for skills_item_data in _skills or []:
            skills_item = AgentSkillSummary.from_dict(skills_item_data)

            skills.append(skills_item)

        tools = []
        _tools = d.pop("tools", UNSET)
        for tools_item_data in _tools or []:
            tools_item = AgentToolSummary.from_dict(tools_item_data)

            tools.append(tools_item)

        agent_out = cls(
            allow_general_subagents=allow_general_subagents,
            created_at=created_at,
            description=description,
            id=id,
            instructions=instructions,
            knowledge_base_ids=knowledge_base_ids,
            memory_mode=memory_mode,
            model_profile_id=model_profile_id,
            model_profile_name=model_profile_name,
            model_tier=model_tier,
            name=name,
            persona_id=persona_id,
            persona_name=persona_name,
            policy_ids=policy_ids,
            skill_version_ids=skill_version_ids,
            tool_ids=tool_ids,
            updated_at=updated_at,
            version=version,
            builtin_tools=builtin_tools,
            knowledge=knowledge,
            skills=skills,
            tools=tools,
        )

        agent_out.additional_properties = d
        return agent_out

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
