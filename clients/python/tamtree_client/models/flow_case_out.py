from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.case_issue import CaseIssue
    from ..models.case_last_result import CaseLastResult
    from ..models.flow_case_out_fixture_type_0 import FlowCaseOutFixtureType0
    from ..models.flow_case_out_input import FlowCaseOutInput


T = TypeVar("T", bound="FlowCaseOut")


@_attrs_define
class FlowCaseOut:
    """
    Attributes:
        assertions (list[Any]):
        id (str):
        input_ (FlowCaseOutInput):
        name (str):
        source (str):
        source_run_id (Union[None, str]):
        suite_id (str):
        weight (float):
        basis_changed (Union[None, Unset, bool]):
        fixture (Union['FlowCaseOutFixtureType0', None, Unset]):
        issues (Union[Unset, list['CaseIssue']]):
        last (Union['CaseLastResult', None, Unset]):
        stale (Union[Unset, list[str]]):
        stale_variables (Union[Unset, list[str]]):
    """

    assertions: list[Any]
    id: str
    input_: "FlowCaseOutInput"
    name: str
    source: str
    source_run_id: Union[None, str]
    suite_id: str
    weight: float
    basis_changed: Union[None, Unset, bool] = UNSET
    fixture: Union["FlowCaseOutFixtureType0", None, Unset] = UNSET
    issues: Union[Unset, list["CaseIssue"]] = UNSET
    last: Union["CaseLastResult", None, Unset] = UNSET
    stale: Union[Unset, list[str]] = UNSET
    stale_variables: Union[Unset, list[str]] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.case_last_result import CaseLastResult
        from ..models.flow_case_out_fixture_type_0 import FlowCaseOutFixtureType0

        assertions = self.assertions

        id = self.id

        input_ = self.input_.to_dict()

        name = self.name

        source = self.source

        source_run_id: Union[None, str]
        source_run_id = self.source_run_id

        suite_id = self.suite_id

        weight = self.weight

        basis_changed: Union[None, Unset, bool]
        if isinstance(self.basis_changed, Unset):
            basis_changed = UNSET
        else:
            basis_changed = self.basis_changed

        fixture: Union[None, Unset, dict[str, Any]]
        if isinstance(self.fixture, Unset):
            fixture = UNSET
        elif isinstance(self.fixture, FlowCaseOutFixtureType0):
            fixture = self.fixture.to_dict()
        else:
            fixture = self.fixture

        issues: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.issues, Unset):
            issues = []
            for issues_item_data in self.issues:
                issues_item = issues_item_data.to_dict()
                issues.append(issues_item)

        last: Union[None, Unset, dict[str, Any]]
        if isinstance(self.last, Unset):
            last = UNSET
        elif isinstance(self.last, CaseLastResult):
            last = self.last.to_dict()
        else:
            last = self.last

        stale: Union[Unset, list[str]] = UNSET
        if not isinstance(self.stale, Unset):
            stale = self.stale

        stale_variables: Union[Unset, list[str]] = UNSET
        if not isinstance(self.stale_variables, Unset):
            stale_variables = self.stale_variables

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "assertions": assertions,
                "id": id,
                "input": input_,
                "name": name,
                "source": source,
                "source_run_id": source_run_id,
                "suite_id": suite_id,
                "weight": weight,
            }
        )
        if basis_changed is not UNSET:
            field_dict["basis_changed"] = basis_changed
        if fixture is not UNSET:
            field_dict["fixture"] = fixture
        if issues is not UNSET:
            field_dict["issues"] = issues
        if last is not UNSET:
            field_dict["last"] = last
        if stale is not UNSET:
            field_dict["stale"] = stale
        if stale_variables is not UNSET:
            field_dict["stale_variables"] = stale_variables

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.case_issue import CaseIssue
        from ..models.case_last_result import CaseLastResult
        from ..models.flow_case_out_fixture_type_0 import FlowCaseOutFixtureType0
        from ..models.flow_case_out_input import FlowCaseOutInput

        d = dict(src_dict)
        assertions = cast(list[Any], d.pop("assertions"))

        id = d.pop("id")

        input_ = FlowCaseOutInput.from_dict(d.pop("input"))

        name = d.pop("name")

        source = d.pop("source")

        def _parse_source_run_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        source_run_id = _parse_source_run_id(d.pop("source_run_id"))

        suite_id = d.pop("suite_id")

        weight = d.pop("weight")

        def _parse_basis_changed(data: object) -> Union[None, Unset, bool]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, bool], data)

        basis_changed = _parse_basis_changed(d.pop("basis_changed", UNSET))

        def _parse_fixture(data: object) -> Union["FlowCaseOutFixtureType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                fixture_type_0 = FlowCaseOutFixtureType0.from_dict(data)

                return fixture_type_0
            except:  # noqa: E722
                pass
            return cast(Union["FlowCaseOutFixtureType0", None, Unset], data)

        fixture = _parse_fixture(d.pop("fixture", UNSET))

        issues = []
        _issues = d.pop("issues", UNSET)
        for issues_item_data in _issues or []:
            issues_item = CaseIssue.from_dict(issues_item_data)

            issues.append(issues_item)

        def _parse_last(data: object) -> Union["CaseLastResult", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                last_type_0 = CaseLastResult.from_dict(data)

                return last_type_0
            except:  # noqa: E722
                pass
            return cast(Union["CaseLastResult", None, Unset], data)

        last = _parse_last(d.pop("last", UNSET))

        stale = cast(list[str], d.pop("stale", UNSET))

        stale_variables = cast(list[str], d.pop("stale_variables", UNSET))

        flow_case_out = cls(
            assertions=assertions,
            id=id,
            input_=input_,
            name=name,
            source=source,
            source_run_id=source_run_id,
            suite_id=suite_id,
            weight=weight,
            basis_changed=basis_changed,
            fixture=fixture,
            issues=issues,
            last=last,
            stale=stale,
            stale_variables=stale_variables,
        )

        flow_case_out.additional_properties = d
        return flow_case_out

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
