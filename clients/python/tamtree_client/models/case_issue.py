from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.case_issue_fix_type_0 import CaseIssueFixType0
from ..models.case_issue_kind import CaseIssueKind
from ..types import UNSET, Unset

T = TypeVar("T", bound="CaseIssue")


@_attrs_define
class CaseIssue:
    """
    Attributes:
        kind (CaseIssueKind):
        message (str):
        fix (Union[CaseIssueFixType0, None, Unset]):
        setting (Union[None, Unset, str]):
        step (Union[None, Unset, str]):
        variable (Union[None, Unset, str]):
    """

    kind: CaseIssueKind
    message: str
    fix: Union[CaseIssueFixType0, None, Unset] = UNSET
    setting: Union[None, Unset, str] = UNSET
    step: Union[None, Unset, str] = UNSET
    variable: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        kind = self.kind.value

        message = self.message

        fix: Union[None, Unset, str]
        if isinstance(self.fix, Unset):
            fix = UNSET
        elif isinstance(self.fix, CaseIssueFixType0):
            fix = self.fix.value
        else:
            fix = self.fix

        setting: Union[None, Unset, str]
        if isinstance(self.setting, Unset):
            setting = UNSET
        else:
            setting = self.setting

        step: Union[None, Unset, str]
        if isinstance(self.step, Unset):
            step = UNSET
        else:
            step = self.step

        variable: Union[None, Unset, str]
        if isinstance(self.variable, Unset):
            variable = UNSET
        else:
            variable = self.variable

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "kind": kind,
                "message": message,
            }
        )
        if fix is not UNSET:
            field_dict["fix"] = fix
        if setting is not UNSET:
            field_dict["setting"] = setting
        if step is not UNSET:
            field_dict["step"] = step
        if variable is not UNSET:
            field_dict["variable"] = variable

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        kind = CaseIssueKind(d.pop("kind"))

        message = d.pop("message")

        def _parse_fix(data: object) -> Union[CaseIssueFixType0, None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                fix_type_0 = CaseIssueFixType0(data)

                return fix_type_0
            except:  # noqa: E722
                pass
            return cast(Union[CaseIssueFixType0, None, Unset], data)

        fix = _parse_fix(d.pop("fix", UNSET))

        def _parse_setting(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        setting = _parse_setting(d.pop("setting", UNSET))

        def _parse_step(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        step = _parse_step(d.pop("step", UNSET))

        def _parse_variable(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        variable = _parse_variable(d.pop("variable", UNSET))

        case_issue = cls(
            kind=kind,
            message=message,
            fix=fix,
            setting=setting,
            step=step,
            variable=variable,
        )

        case_issue.additional_properties = d
        return case_issue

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
