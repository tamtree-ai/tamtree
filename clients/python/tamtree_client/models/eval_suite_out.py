from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="EvalSuiteOut")


@_attrs_define
class EvalSuiteOut:
    """
    Attributes:
        case_count (int):
        description (str):
        id (str):
        judge_profile_name (Union[None, str]):
        name (str):
        flow_id (Union[None, Unset, str]):
        kind (Union[Unset, str]):  Default: 'standard'.
    """

    case_count: int
    description: str
    id: str
    judge_profile_name: Union[None, str]
    name: str
    flow_id: Union[None, Unset, str] = UNSET
    kind: Union[Unset, str] = "standard"
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        case_count = self.case_count

        description = self.description

        id = self.id

        judge_profile_name: Union[None, str]
        judge_profile_name = self.judge_profile_name

        name = self.name

        flow_id: Union[None, Unset, str]
        if isinstance(self.flow_id, Unset):
            flow_id = UNSET
        else:
            flow_id = self.flow_id

        kind = self.kind

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "case_count": case_count,
                "description": description,
                "id": id,
                "judge_profile_name": judge_profile_name,
                "name": name,
            }
        )
        if flow_id is not UNSET:
            field_dict["flow_id"] = flow_id
        if kind is not UNSET:
            field_dict["kind"] = kind

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        case_count = d.pop("case_count")

        description = d.pop("description")

        id = d.pop("id")

        def _parse_judge_profile_name(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        judge_profile_name = _parse_judge_profile_name(d.pop("judge_profile_name"))

        name = d.pop("name")

        def _parse_flow_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        flow_id = _parse_flow_id(d.pop("flow_id", UNSET))

        kind = d.pop("kind", UNSET)

        eval_suite_out = cls(
            case_count=case_count,
            description=description,
            id=id,
            judge_profile_name=judge_profile_name,
            name=name,
            flow_id=flow_id,
            kind=kind,
        )

        eval_suite_out.additional_properties = d
        return eval_suite_out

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
