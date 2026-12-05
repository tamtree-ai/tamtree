from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.agent_update_memory_mode_type_0 import AgentUpdateMemoryModeType0
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.agent_update_tool_options_type_0 import AgentUpdateToolOptionsType0
    from ..models.builtin_tool_entry import BuiltinToolEntry


T = TypeVar("T", bound="AgentUpdate")


@_attrs_define
class AgentUpdate:
    """
    Attributes:
        allow_general_subagents (Union[None, Unset, bool]):
        builtin_tools (Union[None, Unset, list['BuiltinToolEntry']]):
        description (Union[None, Unset, str]):
        expected_version (Union[None, Unset, int]):
        instructions (Union[None, Unset, str]):
        knowledge_base_ids (Union[None, Unset, list[str]]):
        memory_mode (Union[AgentUpdateMemoryModeType0, None, Unset]):
        model_profile_id (Union[None, Unset, str]):
        model_tier (Union[None, Unset, str]):
        name (Union[None, Unset, str]):
        persona_id (Union[None, Unset, str]):
        policy_ids (Union[None, Unset, list[str]]):
        skill_version_ids (Union[None, Unset, list[str]]):
        tool_ids (Union[None, Unset, list[str]]):
        tool_options (Union['AgentUpdateToolOptionsType0', None, Unset]):
    """

    allow_general_subagents: Union[None, Unset, bool] = UNSET
    builtin_tools: Union[None, Unset, list["BuiltinToolEntry"]] = UNSET
    description: Union[None, Unset, str] = UNSET
    expected_version: Union[None, Unset, int] = UNSET
    instructions: Union[None, Unset, str] = UNSET
    knowledge_base_ids: Union[None, Unset, list[str]] = UNSET
    memory_mode: Union[AgentUpdateMemoryModeType0, None, Unset] = UNSET
    model_profile_id: Union[None, Unset, str] = UNSET
    model_tier: Union[None, Unset, str] = UNSET
    name: Union[None, Unset, str] = UNSET
    persona_id: Union[None, Unset, str] = UNSET
    policy_ids: Union[None, Unset, list[str]] = UNSET
    skill_version_ids: Union[None, Unset, list[str]] = UNSET
    tool_ids: Union[None, Unset, list[str]] = UNSET
    tool_options: Union["AgentUpdateToolOptionsType0", None, Unset] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.agent_update_tool_options_type_0 import AgentUpdateToolOptionsType0

        allow_general_subagents: Union[None, Unset, bool]
        if isinstance(self.allow_general_subagents, Unset):
            allow_general_subagents = UNSET
        else:
            allow_general_subagents = self.allow_general_subagents

        builtin_tools: Union[None, Unset, list[dict[str, Any]]]
        if isinstance(self.builtin_tools, Unset):
            builtin_tools = UNSET
        elif isinstance(self.builtin_tools, list):
            builtin_tools = []
            for builtin_tools_type_0_item_data in self.builtin_tools:
                builtin_tools_type_0_item = builtin_tools_type_0_item_data.to_dict()
                builtin_tools.append(builtin_tools_type_0_item)

        else:
            builtin_tools = self.builtin_tools

        description: Union[None, Unset, str]
        if isinstance(self.description, Unset):
            description = UNSET
        else:
            description = self.description

        expected_version: Union[None, Unset, int]
        if isinstance(self.expected_version, Unset):
            expected_version = UNSET
        else:
            expected_version = self.expected_version

        instructions: Union[None, Unset, str]
        if isinstance(self.instructions, Unset):
            instructions = UNSET
        else:
            instructions = self.instructions

        knowledge_base_ids: Union[None, Unset, list[str]]
        if isinstance(self.knowledge_base_ids, Unset):
            knowledge_base_ids = UNSET
        elif isinstance(self.knowledge_base_ids, list):
            knowledge_base_ids = self.knowledge_base_ids

        else:
            knowledge_base_ids = self.knowledge_base_ids

        memory_mode: Union[None, Unset, str]
        if isinstance(self.memory_mode, Unset):
            memory_mode = UNSET
        elif isinstance(self.memory_mode, AgentUpdateMemoryModeType0):
            memory_mode = self.memory_mode.value
        else:
            memory_mode = self.memory_mode

        model_profile_id: Union[None, Unset, str]
        if isinstance(self.model_profile_id, Unset):
            model_profile_id = UNSET
        else:
            model_profile_id = self.model_profile_id

        model_tier: Union[None, Unset, str]
        if isinstance(self.model_tier, Unset):
            model_tier = UNSET
        else:
            model_tier = self.model_tier

        name: Union[None, Unset, str]
        if isinstance(self.name, Unset):
            name = UNSET
        else:
            name = self.name

        persona_id: Union[None, Unset, str]
        if isinstance(self.persona_id, Unset):
            persona_id = UNSET
        else:
            persona_id = self.persona_id

        policy_ids: Union[None, Unset, list[str]]
        if isinstance(self.policy_ids, Unset):
            policy_ids = UNSET
        elif isinstance(self.policy_ids, list):
            policy_ids = self.policy_ids

        else:
            policy_ids = self.policy_ids

        skill_version_ids: Union[None, Unset, list[str]]
        if isinstance(self.skill_version_ids, Unset):
            skill_version_ids = UNSET
        elif isinstance(self.skill_version_ids, list):
            skill_version_ids = self.skill_version_ids

        else:
            skill_version_ids = self.skill_version_ids

        tool_ids: Union[None, Unset, list[str]]
        if isinstance(self.tool_ids, Unset):
            tool_ids = UNSET
        elif isinstance(self.tool_ids, list):
            tool_ids = self.tool_ids

        else:
            tool_ids = self.tool_ids

        tool_options: Union[None, Unset, dict[str, Any]]
        if isinstance(self.tool_options, Unset):
            tool_options = UNSET
        elif isinstance(self.tool_options, AgentUpdateToolOptionsType0):
            tool_options = self.tool_options.to_dict()
        else:
            tool_options = self.tool_options

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if allow_general_subagents is not UNSET:
            field_dict["allow_general_subagents"] = allow_general_subagents
        if builtin_tools is not UNSET:
            field_dict["builtin_tools"] = builtin_tools
        if description is not UNSET:
            field_dict["description"] = description
        if expected_version is not UNSET:
            field_dict["expected_version"] = expected_version
        if instructions is not UNSET:
            field_dict["instructions"] = instructions
        if knowledge_base_ids is not UNSET:
            field_dict["knowledge_base_ids"] = knowledge_base_ids
        if memory_mode is not UNSET:
            field_dict["memory_mode"] = memory_mode
        if model_profile_id is not UNSET:
            field_dict["model_profile_id"] = model_profile_id
        if model_tier is not UNSET:
            field_dict["model_tier"] = model_tier
        if name is not UNSET:
            field_dict["name"] = name
        if persona_id is not UNSET:
            field_dict["persona_id"] = persona_id
        if policy_ids is not UNSET:
            field_dict["policy_ids"] = policy_ids
        if skill_version_ids is not UNSET:
            field_dict["skill_version_ids"] = skill_version_ids
        if tool_ids is not UNSET:
            field_dict["tool_ids"] = tool_ids
        if tool_options is not UNSET:
            field_dict["tool_options"] = tool_options

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.agent_update_tool_options_type_0 import AgentUpdateToolOptionsType0
        from ..models.builtin_tool_entry import BuiltinToolEntry

        d = dict(src_dict)

        def _parse_allow_general_subagents(data: object) -> Union[None, Unset, bool]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, bool], data)

        allow_general_subagents = _parse_allow_general_subagents(d.pop("allow_general_subagents", UNSET))

        def _parse_builtin_tools(data: object) -> Union[None, Unset, list["BuiltinToolEntry"]]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                builtin_tools_type_0 = []
                _builtin_tools_type_0 = data
                for builtin_tools_type_0_item_data in _builtin_tools_type_0:
                    builtin_tools_type_0_item = BuiltinToolEntry.from_dict(builtin_tools_type_0_item_data)

                    builtin_tools_type_0.append(builtin_tools_type_0_item)

                return builtin_tools_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, list["BuiltinToolEntry"]], data)

        builtin_tools = _parse_builtin_tools(d.pop("builtin_tools", UNSET))

        def _parse_description(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        description = _parse_description(d.pop("description", UNSET))

        def _parse_expected_version(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        expected_version = _parse_expected_version(d.pop("expected_version", UNSET))

        def _parse_instructions(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        instructions = _parse_instructions(d.pop("instructions", UNSET))

        def _parse_knowledge_base_ids(data: object) -> Union[None, Unset, list[str]]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                knowledge_base_ids_type_0 = cast(list[str], data)

                return knowledge_base_ids_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, list[str]], data)

        knowledge_base_ids = _parse_knowledge_base_ids(d.pop("knowledge_base_ids", UNSET))

        def _parse_memory_mode(data: object) -> Union[AgentUpdateMemoryModeType0, None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                memory_mode_type_0 = AgentUpdateMemoryModeType0(data)

                return memory_mode_type_0
            except:  # noqa: E722
                pass
            return cast(Union[AgentUpdateMemoryModeType0, None, Unset], data)

        memory_mode = _parse_memory_mode(d.pop("memory_mode", UNSET))

        def _parse_model_profile_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        model_profile_id = _parse_model_profile_id(d.pop("model_profile_id", UNSET))

        def _parse_model_tier(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        model_tier = _parse_model_tier(d.pop("model_tier", UNSET))

        def _parse_name(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        name = _parse_name(d.pop("name", UNSET))

        def _parse_persona_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        persona_id = _parse_persona_id(d.pop("persona_id", UNSET))

        def _parse_policy_ids(data: object) -> Union[None, Unset, list[str]]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                policy_ids_type_0 = cast(list[str], data)

                return policy_ids_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, list[str]], data)

        policy_ids = _parse_policy_ids(d.pop("policy_ids", UNSET))

        def _parse_skill_version_ids(data: object) -> Union[None, Unset, list[str]]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                skill_version_ids_type_0 = cast(list[str], data)

                return skill_version_ids_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, list[str]], data)

        skill_version_ids = _parse_skill_version_ids(d.pop("skill_version_ids", UNSET))

        def _parse_tool_ids(data: object) -> Union[None, Unset, list[str]]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                tool_ids_type_0 = cast(list[str], data)

                return tool_ids_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, list[str]], data)

        tool_ids = _parse_tool_ids(d.pop("tool_ids", UNSET))

        def _parse_tool_options(data: object) -> Union["AgentUpdateToolOptionsType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                tool_options_type_0 = AgentUpdateToolOptionsType0.from_dict(data)

                return tool_options_type_0
            except:  # noqa: E722
                pass
            return cast(Union["AgentUpdateToolOptionsType0", None, Unset], data)

        tool_options = _parse_tool_options(d.pop("tool_options", UNSET))

        agent_update = cls(
            allow_general_subagents=allow_general_subagents,
            builtin_tools=builtin_tools,
            description=description,
            expected_version=expected_version,
            instructions=instructions,
            knowledge_base_ids=knowledge_base_ids,
            memory_mode=memory_mode,
            model_profile_id=model_profile_id,
            model_tier=model_tier,
            name=name,
            persona_id=persona_id,
            policy_ids=policy_ids,
            skill_version_ids=skill_version_ids,
            tool_ids=tool_ids,
            tool_options=tool_options,
        )

        agent_update.additional_properties = d
        return agent_update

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
