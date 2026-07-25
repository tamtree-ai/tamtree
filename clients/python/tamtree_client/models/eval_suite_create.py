from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="EvalSuiteCreate")


@_attrs_define
class EvalSuiteCreate:
    """
    Attributes:
        name (str):
        description (Union[Unset, str]):  Default: ''.
        judge_profile_name (Union[None, Unset, str]):
    """

    name: str
    description: Union[Unset, str] = ""
    judge_profile_name: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        description = self.description

        judge_profile_name: Union[None, Unset, str]
        if isinstance(self.judge_profile_name, Unset):
            judge_profile_name = UNSET
        else:
            judge_profile_name = self.judge_profile_name

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "name": name,
            }
        )
        if description is not UNSET:
            field_dict["description"] = description
        if judge_profile_name is not UNSET:
            field_dict["judge_profile_name"] = judge_profile_name

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        name = d.pop("name")

        description = d.pop("description", UNSET)

        def _parse_judge_profile_name(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        judge_profile_name = _parse_judge_profile_name(d.pop("judge_profile_name", UNSET))

        eval_suite_create = cls(
            name=name,
            description=description,
            judge_profile_name=judge_profile_name,
        )

        eval_suite_create.additional_properties = d
        return eval_suite_create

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
