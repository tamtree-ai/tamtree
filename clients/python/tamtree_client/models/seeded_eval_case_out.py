from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.seeded_eval_case_out_fixture_type_0 import SeededEvalCaseOutFixtureType0
    from ..models.seeded_eval_case_out_input import SeededEvalCaseOutInput
    from ..models.seeded_eval_case_out_suggested_checks_item import SeededEvalCaseOutSuggestedChecksItem


T = TypeVar("T", bound="SeededEvalCaseOut")


@_attrs_define
class SeededEvalCaseOut:
    """
    Attributes:
        assertions (list[Any]):
        id (str):
        input_ (SeededEvalCaseOutInput):
        name (str):
        source (str):
        source_run_id (Union[None, str]):
        suite_id (str):
        weight (float):
        basis_changed (Union[None, Unset, bool]):
        checked_step (Union[None, Unset, str]):
        fixture (Union['SeededEvalCaseOutFixtureType0', None, Unset]):
        output_step (Union[None, Unset, str]):
        stale (Union[Unset, list[str]]):
        stale_variables (Union[Unset, list[str]]):
        suggested_checks (Union[Unset, list['SeededEvalCaseOutSuggestedChecksItem']]):
    """

    assertions: list[Any]
    id: str
    input_: "SeededEvalCaseOutInput"
    name: str
    source: str
    source_run_id: Union[None, str]
    suite_id: str
    weight: float
    basis_changed: Union[None, Unset, bool] = UNSET
    checked_step: Union[None, Unset, str] = UNSET
    fixture: Union["SeededEvalCaseOutFixtureType0", None, Unset] = UNSET
    output_step: Union[None, Unset, str] = UNSET
    stale: Union[Unset, list[str]] = UNSET
    stale_variables: Union[Unset, list[str]] = UNSET
    suggested_checks: Union[Unset, list["SeededEvalCaseOutSuggestedChecksItem"]] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.seeded_eval_case_out_fixture_type_0 import SeededEvalCaseOutFixtureType0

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

        checked_step: Union[None, Unset, str]
        if isinstance(self.checked_step, Unset):
            checked_step = UNSET
        else:
            checked_step = self.checked_step

        fixture: Union[None, Unset, dict[str, Any]]
        if isinstance(self.fixture, Unset):
            fixture = UNSET
        elif isinstance(self.fixture, SeededEvalCaseOutFixtureType0):
            fixture = self.fixture.to_dict()
        else:
            fixture = self.fixture

        output_step: Union[None, Unset, str]
        if isinstance(self.output_step, Unset):
            output_step = UNSET
        else:
            output_step = self.output_step

        stale: Union[Unset, list[str]] = UNSET
        if not isinstance(self.stale, Unset):
            stale = self.stale

        stale_variables: Union[Unset, list[str]] = UNSET
        if not isinstance(self.stale_variables, Unset):
            stale_variables = self.stale_variables

        suggested_checks: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.suggested_checks, Unset):
            suggested_checks = []
            for suggested_checks_item_data in self.suggested_checks:
                suggested_checks_item = suggested_checks_item_data.to_dict()
                suggested_checks.append(suggested_checks_item)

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
        if checked_step is not UNSET:
            field_dict["checked_step"] = checked_step
        if fixture is not UNSET:
            field_dict["fixture"] = fixture
        if output_step is not UNSET:
            field_dict["output_step"] = output_step
        if stale is not UNSET:
            field_dict["stale"] = stale
        if stale_variables is not UNSET:
            field_dict["stale_variables"] = stale_variables
        if suggested_checks is not UNSET:
            field_dict["suggested_checks"] = suggested_checks

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.seeded_eval_case_out_fixture_type_0 import SeededEvalCaseOutFixtureType0
        from ..models.seeded_eval_case_out_input import SeededEvalCaseOutInput
        from ..models.seeded_eval_case_out_suggested_checks_item import SeededEvalCaseOutSuggestedChecksItem

        d = dict(src_dict)
        assertions = cast(list[Any], d.pop("assertions"))

        id = d.pop("id")

        input_ = SeededEvalCaseOutInput.from_dict(d.pop("input"))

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

        def _parse_checked_step(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        checked_step = _parse_checked_step(d.pop("checked_step", UNSET))

        def _parse_fixture(data: object) -> Union["SeededEvalCaseOutFixtureType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                fixture_type_0 = SeededEvalCaseOutFixtureType0.from_dict(data)

                return fixture_type_0
            except:  # noqa: E722
                pass
            return cast(Union["SeededEvalCaseOutFixtureType0", None, Unset], data)

        fixture = _parse_fixture(d.pop("fixture", UNSET))

        def _parse_output_step(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        output_step = _parse_output_step(d.pop("output_step", UNSET))

        stale = cast(list[str], d.pop("stale", UNSET))

        stale_variables = cast(list[str], d.pop("stale_variables", UNSET))

        suggested_checks = []
        _suggested_checks = d.pop("suggested_checks", UNSET)
        for suggested_checks_item_data in _suggested_checks or []:
            suggested_checks_item = SeededEvalCaseOutSuggestedChecksItem.from_dict(suggested_checks_item_data)

            suggested_checks.append(suggested_checks_item)

        seeded_eval_case_out = cls(
            assertions=assertions,
            id=id,
            input_=input_,
            name=name,
            source=source,
            source_run_id=source_run_id,
            suite_id=suite_id,
            weight=weight,
            basis_changed=basis_changed,
            checked_step=checked_step,
            fixture=fixture,
            output_step=output_step,
            stale=stale,
            stale_variables=stale_variables,
            suggested_checks=suggested_checks,
        )

        seeded_eval_case_out.additional_properties = d
        return seeded_eval_case_out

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
