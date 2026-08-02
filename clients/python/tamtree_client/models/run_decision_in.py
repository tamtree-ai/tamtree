from collections.abc import Mapping
from typing import Any, TypeVar, Union

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.run_decision_in_decision import RunDecisionInDecision
from ..types import UNSET, Unset

T = TypeVar("T", bound="RunDecisionIn")


@_attrs_define
class RunDecisionIn:
    """One answer to a run parked on a §6.8 approval gate. `node_id` names the
    gate being answered — carried so a client that raced a resume is answering
    something it can still identify, and so the audit row says *what* was
    approved rather than only that something was.

        Attributes:
            decision (RunDecisionInDecision):
            node_id (str):
            message (Union[Unset, str]):  Default: ''.
    """

    decision: RunDecisionInDecision
    node_id: str
    message: Union[Unset, str] = ""
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        decision = self.decision.value

        node_id = self.node_id

        message = self.message

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "decision": decision,
                "node_id": node_id,
            }
        )
        if message is not UNSET:
            field_dict["message"] = message

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        decision = RunDecisionInDecision(d.pop("decision"))

        node_id = d.pop("node_id")

        message = d.pop("message", UNSET)

        run_decision_in = cls(
            decision=decision,
            node_id=node_id,
            message=message,
        )

        run_decision_in.additional_properties = d
        return run_decision_in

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
