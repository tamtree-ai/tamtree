from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.plan_gate_out_reason import PlanGateOutReason

T = TypeVar("T", bound="PlanGateOut")


@_attrs_define
class PlanGateOut:
    """continue-gating D1: a start the run panel can't run from, and why.
    `step` is the step the reason names; starting there instead is the fix.

        Attributes:
            node_id (str):
            reason (PlanGateOutReason):
            step (str):
    """

    node_id: str
    reason: PlanGateOutReason
    step: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        node_id = self.node_id

        reason = self.reason.value

        step = self.step

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "node_id": node_id,
                "reason": reason,
                "step": step,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        node_id = d.pop("node_id")

        reason = PlanGateOutReason(d.pop("reason"))

        step = d.pop("step")

        plan_gate_out = cls(
            node_id=node_id,
            reason=reason,
            step=step,
        )

        plan_gate_out.additional_properties = d
        return plan_gate_out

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
