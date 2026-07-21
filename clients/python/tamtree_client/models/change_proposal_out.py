import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

T = TypeVar("T", bound="ChangeProposalOut")


@_attrs_define
class ChangeProposalOut:
    """
    Attributes:
        agent_id (Union[None, str]):
        applied_at (Union[None, datetime.datetime]):
        created_at (datetime.datetime):
        current_value (str):
        flow_id (str):
        id (str):
        member_name (Union[None, str]):
        node_id (str):
        param (str):
        proposed_value (str):
        rationale (str):
        run_id (Union[None, str]):
        status (str):
    """

    agent_id: Union[None, str]
    applied_at: Union[None, datetime.datetime]
    created_at: datetime.datetime
    current_value: str
    flow_id: str
    id: str
    member_name: Union[None, str]
    node_id: str
    param: str
    proposed_value: str
    rationale: str
    run_id: Union[None, str]
    status: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        agent_id: Union[None, str]
        agent_id = self.agent_id

        applied_at: Union[None, str]
        if isinstance(self.applied_at, datetime.datetime):
            applied_at = self.applied_at.isoformat()
        else:
            applied_at = self.applied_at

        created_at = self.created_at.isoformat()

        current_value = self.current_value

        flow_id = self.flow_id

        id = self.id

        member_name: Union[None, str]
        member_name = self.member_name

        node_id = self.node_id

        param = self.param

        proposed_value = self.proposed_value

        rationale = self.rationale

        run_id: Union[None, str]
        run_id = self.run_id

        status = self.status

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "agent_id": agent_id,
                "applied_at": applied_at,
                "created_at": created_at,
                "current_value": current_value,
                "flow_id": flow_id,
                "id": id,
                "member_name": member_name,
                "node_id": node_id,
                "param": param,
                "proposed_value": proposed_value,
                "rationale": rationale,
                "run_id": run_id,
                "status": status,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)

        def _parse_agent_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        agent_id = _parse_agent_id(d.pop("agent_id"))

        def _parse_applied_at(data: object) -> Union[None, datetime.datetime]:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                applied_at_type_0 = isoparse(data)

                return applied_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, datetime.datetime], data)

        applied_at = _parse_applied_at(d.pop("applied_at"))

        created_at = isoparse(d.pop("created_at"))

        current_value = d.pop("current_value")

        flow_id = d.pop("flow_id")

        id = d.pop("id")

        def _parse_member_name(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        member_name = _parse_member_name(d.pop("member_name"))

        node_id = d.pop("node_id")

        param = d.pop("param")

        proposed_value = d.pop("proposed_value")

        rationale = d.pop("rationale")

        def _parse_run_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        run_id = _parse_run_id(d.pop("run_id"))

        status = d.pop("status")

        change_proposal_out = cls(
            agent_id=agent_id,
            applied_at=applied_at,
            created_at=created_at,
            current_value=current_value,
            flow_id=flow_id,
            id=id,
            member_name=member_name,
            node_id=node_id,
            param=param,
            proposed_value=proposed_value,
            rationale=rationale,
            run_id=run_id,
            status=status,
        )

        change_proposal_out.additional_properties = d
        return change_proposal_out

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
