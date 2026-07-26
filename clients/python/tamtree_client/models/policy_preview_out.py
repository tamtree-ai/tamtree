from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="PolicyPreviewOut")


@_attrs_define
class PolicyPreviewOut:
    """
    Attributes:
        action (str):
        confidence (float):
        reason (Union[None, str]):
        violated (bool):
    """

    action: str
    confidence: float
    reason: Union[None, str]
    violated: bool
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        action = self.action

        confidence = self.confidence

        reason: Union[None, str]
        reason = self.reason

        violated = self.violated

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "action": action,
                "confidence": confidence,
                "reason": reason,
                "violated": violated,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        action = d.pop("action")

        confidence = d.pop("confidence")

        def _parse_reason(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        reason = _parse_reason(d.pop("reason"))

        violated = d.pop("violated")

        policy_preview_out = cls(
            action=action,
            confidence=confidence,
            reason=reason,
            violated=violated,
        )

        policy_preview_out.additional_properties = d
        return policy_preview_out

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
