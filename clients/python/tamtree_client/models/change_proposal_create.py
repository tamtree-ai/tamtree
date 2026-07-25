from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="ChangeProposalCreate")


@_attrs_define
class ChangeProposalCreate:
    """
    Attributes:
        proposed_value (str):
        run_id (str):
        member_name (Union[None, Unset, str]):
        node_id (Union[None, Unset, str]):
        param (Union[Unset, str]):  Default: 'instructions'.
        rationale (Union[Unset, str]):  Default: ''.
    """

    proposed_value: str
    run_id: str
    member_name: Union[None, Unset, str] = UNSET
    node_id: Union[None, Unset, str] = UNSET
    param: Union[Unset, str] = "instructions"
    rationale: Union[Unset, str] = ""
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        proposed_value = self.proposed_value

        run_id = self.run_id

        member_name: Union[None, Unset, str]
        if isinstance(self.member_name, Unset):
            member_name = UNSET
        else:
            member_name = self.member_name

        node_id: Union[None, Unset, str]
        if isinstance(self.node_id, Unset):
            node_id = UNSET
        else:
            node_id = self.node_id

        param = self.param

        rationale = self.rationale

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "proposed_value": proposed_value,
                "run_id": run_id,
            }
        )
        if member_name is not UNSET:
            field_dict["member_name"] = member_name
        if node_id is not UNSET:
            field_dict["node_id"] = node_id
        if param is not UNSET:
            field_dict["param"] = param
        if rationale is not UNSET:
            field_dict["rationale"] = rationale

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        proposed_value = d.pop("proposed_value")

        run_id = d.pop("run_id")

        def _parse_member_name(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        member_name = _parse_member_name(d.pop("member_name", UNSET))

        def _parse_node_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        node_id = _parse_node_id(d.pop("node_id", UNSET))

        param = d.pop("param", UNSET)

        rationale = d.pop("rationale", UNSET)

        change_proposal_create = cls(
            proposed_value=proposed_value,
            run_id=run_id,
            member_name=member_name,
            node_id=node_id,
            param=param,
            rationale=rationale,
        )

        change_proposal_create.additional_properties = d
        return change_proposal_create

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
