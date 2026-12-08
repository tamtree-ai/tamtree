from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.guardrail_rule_out_config import GuardrailRuleOutConfig


T = TypeVar("T", bound="GuardrailRuleOut")


@_attrs_define
class GuardrailRuleOut:
    """
    Attributes:
        detector (str):
        passes (list[str]):
        tier (str):
        action (Union[None, Unset, str]):
        auto_seed (Union[Unset, bool]):  Default: False.
        config (Union[Unset, GuardrailRuleOutConfig]):
        enabled (Union[Unset, bool]):  Default: True.
        fail_closed (Union[Unset, bool]):  Default: False.
        overridden (Union[Unset, bool]):  Default: False.
        tier_override (Union[None, Unset, str]):
    """

    detector: str
    passes: list[str]
    tier: str
    action: Union[None, Unset, str] = UNSET
    auto_seed: Union[Unset, bool] = False
    config: Union[Unset, "GuardrailRuleOutConfig"] = UNSET
    enabled: Union[Unset, bool] = True
    fail_closed: Union[Unset, bool] = False
    overridden: Union[Unset, bool] = False
    tier_override: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        detector = self.detector

        passes = self.passes

        tier = self.tier

        action: Union[None, Unset, str]
        if isinstance(self.action, Unset):
            action = UNSET
        else:
            action = self.action

        auto_seed = self.auto_seed

        config: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.config, Unset):
            config = self.config.to_dict()

        enabled = self.enabled

        fail_closed = self.fail_closed

        overridden = self.overridden

        tier_override: Union[None, Unset, str]
        if isinstance(self.tier_override, Unset):
            tier_override = UNSET
        else:
            tier_override = self.tier_override

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "detector": detector,
                "passes": passes,
                "tier": tier,
            }
        )
        if action is not UNSET:
            field_dict["action"] = action
        if auto_seed is not UNSET:
            field_dict["auto_seed"] = auto_seed
        if config is not UNSET:
            field_dict["config"] = config
        if enabled is not UNSET:
            field_dict["enabled"] = enabled
        if fail_closed is not UNSET:
            field_dict["fail_closed"] = fail_closed
        if overridden is not UNSET:
            field_dict["overridden"] = overridden
        if tier_override is not UNSET:
            field_dict["tier_override"] = tier_override

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.guardrail_rule_out_config import GuardrailRuleOutConfig

        d = dict(src_dict)
        detector = d.pop("detector")

        passes = cast(list[str], d.pop("passes"))

        tier = d.pop("tier")

        def _parse_action(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        action = _parse_action(d.pop("action", UNSET))

        auto_seed = d.pop("auto_seed", UNSET)

        _config = d.pop("config", UNSET)
        config: Union[Unset, GuardrailRuleOutConfig]
        if isinstance(_config, Unset):
            config = UNSET
        else:
            config = GuardrailRuleOutConfig.from_dict(_config)

        enabled = d.pop("enabled", UNSET)

        fail_closed = d.pop("fail_closed", UNSET)

        overridden = d.pop("overridden", UNSET)

        def _parse_tier_override(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        tier_override = _parse_tier_override(d.pop("tier_override", UNSET))

        guardrail_rule_out = cls(
            detector=detector,
            passes=passes,
            tier=tier,
            action=action,
            auto_seed=auto_seed,
            config=config,
            enabled=enabled,
            fail_closed=fail_closed,
            overridden=overridden,
            tier_override=tier_override,
        )

        guardrail_rule_out.additional_properties = d
        return guardrail_rule_out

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
