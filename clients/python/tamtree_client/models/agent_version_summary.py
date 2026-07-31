import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

T = TypeVar("T", bound="AgentVersionSummary")


@_attrs_define
class AgentVersionSummary:
    """
    Attributes:
        created_at (datetime.datetime):
        instructions_preview (str):
        knowledge_count (int):
        memory_mode (str):
        model_profile_name (Union[None, str]):
        model_tier (Union[None, str]):
        persona_name (Union[None, str]):
        skill_count (int):
        tool_count (int):
        version (int):
    """

    created_at: datetime.datetime
    instructions_preview: str
    knowledge_count: int
    memory_mode: str
    model_profile_name: Union[None, str]
    model_tier: Union[None, str]
    persona_name: Union[None, str]
    skill_count: int
    tool_count: int
    version: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        created_at = self.created_at.isoformat()

        instructions_preview = self.instructions_preview

        knowledge_count = self.knowledge_count

        memory_mode = self.memory_mode

        model_profile_name: Union[None, str]
        model_profile_name = self.model_profile_name

        model_tier: Union[None, str]
        model_tier = self.model_tier

        persona_name: Union[None, str]
        persona_name = self.persona_name

        skill_count = self.skill_count

        tool_count = self.tool_count

        version = self.version

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "created_at": created_at,
                "instructions_preview": instructions_preview,
                "knowledge_count": knowledge_count,
                "memory_mode": memory_mode,
                "model_profile_name": model_profile_name,
                "model_tier": model_tier,
                "persona_name": persona_name,
                "skill_count": skill_count,
                "tool_count": tool_count,
                "version": version,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        created_at = isoparse(d.pop("created_at"))

        instructions_preview = d.pop("instructions_preview")

        knowledge_count = d.pop("knowledge_count")

        memory_mode = d.pop("memory_mode")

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

        def _parse_persona_name(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        persona_name = _parse_persona_name(d.pop("persona_name"))

        skill_count = d.pop("skill_count")

        tool_count = d.pop("tool_count")

        version = d.pop("version")

        agent_version_summary = cls(
            created_at=created_at,
            instructions_preview=instructions_preview,
            knowledge_count=knowledge_count,
            memory_mode=memory_mode,
            model_profile_name=model_profile_name,
            model_tier=model_tier,
            persona_name=persona_name,
            skill_count=skill_count,
            tool_count=tool_count,
            version=version,
        )

        agent_version_summary.additional_properties = d
        return agent_version_summary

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
