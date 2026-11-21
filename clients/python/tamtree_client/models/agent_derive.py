from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.agent_derive_overrides import AgentDeriveOverrides


T = TypeVar("T", bound="AgentDerive")


@_attrs_define
class AgentDerive:
    """LA5 Save as new agent: a crew's changes to this agent, kept as an agent
    of its own. `overrides` is the member-shaped record: the lead's
    `overrides` param, or a member entry's override keys.

        Attributes:
            name (str):
            overrides (Union[Unset, AgentDeriveOverrides]):
    """

    name: str
    overrides: Union[Unset, "AgentDeriveOverrides"] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        overrides: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.overrides, Unset):
            overrides = self.overrides.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "name": name,
            }
        )
        if overrides is not UNSET:
            field_dict["overrides"] = overrides

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.agent_derive_overrides import AgentDeriveOverrides

        d = dict(src_dict)
        name = d.pop("name")

        _overrides = d.pop("overrides", UNSET)
        overrides: Union[Unset, AgentDeriveOverrides]
        if isinstance(_overrides, Unset):
            overrides = UNSET
        else:
            overrides = AgentDeriveOverrides.from_dict(_overrides)

        agent_derive = cls(
            name=name,
            overrides=overrides,
        )

        agent_derive.additional_properties = d
        return agent_derive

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
