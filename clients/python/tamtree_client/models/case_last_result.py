from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="CaseLastResult")


@_attrs_define
class CaseLastResult:
    """
    Attributes:
        eval_run_id (str):
        passed (bool):
        detail (Union[None, Unset, str]):
        first_failure (Union[None, Unset, str]):
        flow_version (Union[Unset, int]):  Default: 0.
    """

    eval_run_id: str
    passed: bool
    detail: Union[None, Unset, str] = UNSET
    first_failure: Union[None, Unset, str] = UNSET
    flow_version: Union[Unset, int] = 0
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        eval_run_id = self.eval_run_id

        passed = self.passed

        detail: Union[None, Unset, str]
        if isinstance(self.detail, Unset):
            detail = UNSET
        else:
            detail = self.detail

        first_failure: Union[None, Unset, str]
        if isinstance(self.first_failure, Unset):
            first_failure = UNSET
        else:
            first_failure = self.first_failure

        flow_version = self.flow_version

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "eval_run_id": eval_run_id,
                "passed": passed,
            }
        )
        if detail is not UNSET:
            field_dict["detail"] = detail
        if first_failure is not UNSET:
            field_dict["first_failure"] = first_failure
        if flow_version is not UNSET:
            field_dict["flow_version"] = flow_version

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        eval_run_id = d.pop("eval_run_id")

        passed = d.pop("passed")

        def _parse_detail(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        detail = _parse_detail(d.pop("detail", UNSET))

        def _parse_first_failure(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        first_failure = _parse_first_failure(d.pop("first_failure", UNSET))

        flow_version = d.pop("flow_version", UNSET)

        case_last_result = cls(
            eval_run_id=eval_run_id,
            passed=passed,
            detail=detail,
            first_failure=first_failure,
            flow_version=flow_version,
        )

        case_last_result.additional_properties = d
        return case_last_result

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
