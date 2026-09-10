from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="AgentDeltaOut")


@_attrs_define
class AgentDeltaOut:
    """`07 §2.3` — what reusing this agent would not bring with it.

    Attributes:
        verdict (str):
        missing_policies (Union[Unset, list[str]]):
        missing_skills (Union[Unset, list[str]]):
        persona_conflict (Union[Unset, bool]):  Default: False.
    """

    verdict: str
    missing_policies: Union[Unset, list[str]] = UNSET
    missing_skills: Union[Unset, list[str]] = UNSET
    persona_conflict: Union[Unset, bool] = False
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        verdict = self.verdict

        missing_policies: Union[Unset, list[str]] = UNSET
        if not isinstance(self.missing_policies, Unset):
            missing_policies = self.missing_policies

        missing_skills: Union[Unset, list[str]] = UNSET
        if not isinstance(self.missing_skills, Unset):
            missing_skills = self.missing_skills

        persona_conflict = self.persona_conflict

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "verdict": verdict,
            }
        )
        if missing_policies is not UNSET:
            field_dict["missing_policies"] = missing_policies
        if missing_skills is not UNSET:
            field_dict["missing_skills"] = missing_skills
        if persona_conflict is not UNSET:
            field_dict["persona_conflict"] = persona_conflict

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        verdict = d.pop("verdict")

        missing_policies = cast(list[str], d.pop("missing_policies", UNSET))

        missing_skills = cast(list[str], d.pop("missing_skills", UNSET))

        persona_conflict = d.pop("persona_conflict", UNSET)

        agent_delta_out = cls(
            verdict=verdict,
            missing_policies=missing_policies,
            missing_skills=missing_skills,
            persona_conflict=persona_conflict,
        )

        agent_delta_out.additional_properties = d
        return agent_delta_out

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
