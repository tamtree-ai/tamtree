from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.agent_create_memory_mode import AgentCreateMemoryMode
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.agent_create_tool_options_type_0 import AgentCreateToolOptionsType0
    from ..models.builtin_tool_entry import BuiltinToolEntry


T = TypeVar("T", bound="AgentCreate")


@_attrs_define
class AgentCreate:
    """
    Attributes:
        name (str):
        allow_general_subagents (Union[Unset, bool]):  Default: False.
        builtin_tools (Union[Unset, list['BuiltinToolEntry']]):
        description (Union[None, Unset, str]):
        instructions (Union[Unset, str]):  Default: 'You are the lead agent of this crew.'.
        knowledge_base_ids (Union[Unset, list[str]]):
        memory_mode (Union[Unset, AgentCreateMemoryMode]):  Default: AgentCreateMemoryMode.LONG_TERM.
        model_profile_id (Union[None, Unset, str]):
        model_tier (Union[None, Unset, str]):
        persona_id (Union[None, Unset, str]):
        policy_ids (Union[Unset, list[str]]):
        skill_version_ids (Union[Unset, list[str]]):
        tool_ids (Union[Unset, list[str]]):
        tool_options (Union['AgentCreateToolOptionsType0', None, Unset]):
    """

    name: str
    allow_general_subagents: Union[Unset, bool] = False
    builtin_tools: Union[Unset, list["BuiltinToolEntry"]] = UNSET
    description: Union[None, Unset, str] = UNSET
    instructions: Union[Unset, str] = "You are the lead agent of this crew."
    knowledge_base_ids: Union[Unset, list[str]] = UNSET
    memory_mode: Union[Unset, AgentCreateMemoryMode] = AgentCreateMemoryMode.LONG_TERM
    model_profile_id: Union[None, Unset, str] = UNSET
    model_tier: Union[None, Unset, str] = UNSET
    persona_id: Union[None, Unset, str] = UNSET
    policy_ids: Union[Unset, list[str]] = UNSET
    skill_version_ids: Union[Unset, list[str]] = UNSET
    tool_ids: Union[Unset, list[str]] = UNSET
    tool_options: Union["AgentCreateToolOptionsType0", None, Unset] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.agent_create_tool_options_type_0 import AgentCreateToolOptionsType0

        name = self.name

        allow_general_subagents = self.allow_general_subagents

        builtin_tools: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.builtin_tools, Unset):
            builtin_tools = []
            for builtin_tools_item_data in self.builtin_tools:
                builtin_tools_item = builtin_tools_item_data.to_dict()
                builtin_tools.append(builtin_tools_item)

        description: Union[None, Unset, str]
        if isinstance(self.description, Unset):
            description = UNSET
        else:
            description = self.description

        instructions = self.instructions

        knowledge_base_ids: Union[Unset, list[str]] = UNSET
        if not isinstance(self.knowledge_base_ids, Unset):
            knowledge_base_ids = self.knowledge_base_ids

        memory_mode: Union[Unset, str] = UNSET
        if not isinstance(self.memory_mode, Unset):
            memory_mode = self.memory_mode.value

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

        persona_id: Union[None, Unset, str]
        if isinstance(self.persona_id, Unset):
            persona_id = UNSET
        else:
            persona_id = self.persona_id

        policy_ids: Union[Unset, list[str]] = UNSET
        if not isinstance(self.policy_ids, Unset):
            policy_ids = self.policy_ids

        skill_version_ids: Union[Unset, list[str]] = UNSET
        if not isinstance(self.skill_version_ids, Unset):
            skill_version_ids = self.skill_version_ids

        tool_ids: Union[Unset, list[str]] = UNSET
        if not isinstance(self.tool_ids, Unset):
            tool_ids = self.tool_ids

        tool_options: Union[None, Unset, dict[str, Any]]
        if isinstance(self.tool_options, Unset):
            tool_options = UNSET
        elif isinstance(self.tool_options, AgentCreateToolOptionsType0):
            tool_options = self.tool_options.to_dict()
        else:
            tool_options = self.tool_options

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "name": name,
            }
        )
        if allow_general_subagents is not UNSET:
            field_dict["allow_general_subagents"] = allow_general_subagents
        if builtin_tools is not UNSET:
            field_dict["builtin_tools"] = builtin_tools
        if description is not UNSET:
            field_dict["description"] = description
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
        from ..models.agent_create_tool_options_type_0 import AgentCreateToolOptionsType0
        from ..models.builtin_tool_entry import BuiltinToolEntry

        d = dict(src_dict)
        name = d.pop("name")

        allow_general_subagents = d.pop("allow_general_subagents", UNSET)

        builtin_tools = []
        _builtin_tools = d.pop("builtin_tools", UNSET)
        for builtin_tools_item_data in _builtin_tools or []:
            builtin_tools_item = BuiltinToolEntry.from_dict(builtin_tools_item_data)

            builtin_tools.append(builtin_tools_item)

        def _parse_description(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        description = _parse_description(d.pop("description", UNSET))

        instructions = d.pop("instructions", UNSET)

        knowledge_base_ids = cast(list[str], d.pop("knowledge_base_ids", UNSET))

        _memory_mode = d.pop("memory_mode", UNSET)
        memory_mode: Union[Unset, AgentCreateMemoryMode]
        if isinstance(_memory_mode, Unset):
            memory_mode = UNSET
        else:
            memory_mode = AgentCreateMemoryMode(_memory_mode)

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

        def _parse_persona_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        persona_id = _parse_persona_id(d.pop("persona_id", UNSET))

        policy_ids = cast(list[str], d.pop("policy_ids", UNSET))

        skill_version_ids = cast(list[str], d.pop("skill_version_ids", UNSET))

        tool_ids = cast(list[str], d.pop("tool_ids", UNSET))

        def _parse_tool_options(data: object) -> Union["AgentCreateToolOptionsType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                tool_options_type_0 = AgentCreateToolOptionsType0.from_dict(data)

                return tool_options_type_0
            except:  # noqa: E722
                pass
            return cast(Union["AgentCreateToolOptionsType0", None, Unset], data)

        tool_options = _parse_tool_options(d.pop("tool_options", UNSET))

        agent_create = cls(
            name=name,
            allow_general_subagents=allow_general_subagents,
            builtin_tools=builtin_tools,
            description=description,
            instructions=instructions,
            knowledge_base_ids=knowledge_base_ids,
            memory_mode=memory_mode,
            model_profile_id=model_profile_id,
            model_tier=model_tier,
            persona_id=persona_id,
            policy_ids=policy_ids,
            skill_version_ids=skill_version_ids,
            tool_ids=tool_ids,
            tool_options=tool_options,
        )

        agent_create.additional_properties = d
        return agent_create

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
