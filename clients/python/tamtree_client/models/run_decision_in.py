from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.run_decision_in_decision_type_0 import RunDecisionInDecisionType0
from ..types import UNSET, Unset

T = TypeVar("T", bound="RunDecisionIn")


@_attrs_define
class RunDecisionIn:
    """One answer to a run parked for a person. `node_id` names the gate being
    answered — carried so a client that raced a resume is answering something
    it can still identify, and so the audit row says *what* was approved rather
    than only that something was.

    Both fields are optional because a run parks for two different reasons. A
    §6.8 approval gate wants a verdict, and `node_id` identifies which gate. A
    crew node's `request_human_input` (P4.10b) wants prose — the agent asked a
    question — and forcing an approve/reject onto it would hand the harness a
    decision dict where it is waiting for a reply string, which resumes the
    agent with nonsense. Omitting `decision` sends `message` through as a plain
    reply; the park's own event supplies the node id.

        Attributes:
            decision (Union[None, RunDecisionInDecisionType0, Unset]):
            message (Union[Unset, str]):  Default: ''.
            node_id (Union[Unset, str]):  Default: ''.
    """

    decision: Union[None, RunDecisionInDecisionType0, Unset] = UNSET
    message: Union[Unset, str] = ""
    node_id: Union[Unset, str] = ""
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        decision: Union[None, Unset, str]
        if isinstance(self.decision, Unset):
            decision = UNSET
        elif isinstance(self.decision, RunDecisionInDecisionType0):
            decision = self.decision.value
        else:
            decision = self.decision

        message = self.message

        node_id = self.node_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if decision is not UNSET:
            field_dict["decision"] = decision
        if message is not UNSET:
            field_dict["message"] = message
        if node_id is not UNSET:
            field_dict["node_id"] = node_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)

        def _parse_decision(data: object) -> Union[None, RunDecisionInDecisionType0, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                decision_type_0 = RunDecisionInDecisionType0(data)

                return decision_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, RunDecisionInDecisionType0, Unset], data)

        decision = _parse_decision(d.pop("decision", UNSET))

        message = d.pop("message", UNSET)

        node_id = d.pop("node_id", UNSET)

        run_decision_in = cls(
            decision=decision,
            message=message,
            node_id=node_id,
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
