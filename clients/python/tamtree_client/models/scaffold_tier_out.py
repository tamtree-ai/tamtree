from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="ScaffoldTierOut")


@_attrs_define
class ScaffoldTierOut:
    """One family's answer for one authoring tier (B5).

    Attributes:
        supported (bool): §17.8's capability matrix (`SUPPORTED_TIERS`) accepts this family/tier pair. Says nothing
            about whether a scaffold exists for it yet — see `command`.
        tier (str): "code" or "declarative".
        command (Union[None, Unset, str]): The exact `tamtree new …` invocation, with `<name>` where the author types
            theirs. Null when `tamtree new` would refuse the pair today, so a UI cannot offer a command the CLI does not
            accept.
        unavailable (Union[None, Unset, str]): Why `tamtree new` refuses, in its own words — either the matrix
            forbidding the tier, or the tier being allowed with no template shipped yet. Null exactly when `command` is set.
    """

    supported: bool
    tier: str
    command: Union[None, Unset, str] = UNSET
    unavailable: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        supported = self.supported

        tier = self.tier

        command: Union[None, Unset, str]
        if isinstance(self.command, Unset):
            command = UNSET
        else:
            command = self.command

        unavailable: Union[None, Unset, str]
        if isinstance(self.unavailable, Unset):
            unavailable = UNSET
        else:
            unavailable = self.unavailable

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "supported": supported,
                "tier": tier,
            }
        )
        if command is not UNSET:
            field_dict["command"] = command
        if unavailable is not UNSET:
            field_dict["unavailable"] = unavailable

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        supported = d.pop("supported")

        tier = d.pop("tier")

        def _parse_command(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        command = _parse_command(d.pop("command", UNSET))

        def _parse_unavailable(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        unavailable = _parse_unavailable(d.pop("unavailable", UNSET))

        scaffold_tier_out = cls(
            supported=supported,
            tier=tier,
            command=command,
            unavailable=unavailable,
        )

        scaffold_tier_out.additional_properties = d
        return scaffold_tier_out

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
