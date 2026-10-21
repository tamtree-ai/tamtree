from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.eval_case_out_fixture_type_0 import EvalCaseOutFixtureType0
    from ..models.eval_case_out_input import EvalCaseOutInput


T = TypeVar("T", bound="EvalCaseOut")


@_attrs_define
class EvalCaseOut:
    """
    Attributes:
        assertions (list[Any]):
        id (str):
        input_ (EvalCaseOutInput):
        name (str):
        source (str):
        source_run_id (Union[None, str]):
        suite_id (str):
        weight (float):
        fixture (Union['EvalCaseOutFixtureType0', None, Unset]):
        stale (Union[Unset, list[str]]):
    """

    assertions: list[Any]
    id: str
    input_: "EvalCaseOutInput"
    name: str
    source: str
    source_run_id: Union[None, str]
    suite_id: str
    weight: float
    fixture: Union["EvalCaseOutFixtureType0", None, Unset] = UNSET
    stale: Union[Unset, list[str]] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.eval_case_out_fixture_type_0 import EvalCaseOutFixtureType0

        assertions = self.assertions

        id = self.id

        input_ = self.input_.to_dict()

        name = self.name

        source = self.source

        source_run_id: Union[None, str]
        source_run_id = self.source_run_id

        suite_id = self.suite_id

        weight = self.weight

        fixture: Union[None, Unset, dict[str, Any]]
        if isinstance(self.fixture, Unset):
            fixture = UNSET
        elif isinstance(self.fixture, EvalCaseOutFixtureType0):
            fixture = self.fixture.to_dict()
        else:
            fixture = self.fixture

        stale: Union[Unset, list[str]] = UNSET
        if not isinstance(self.stale, Unset):
            stale = self.stale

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
        if fixture is not UNSET:
            field_dict["fixture"] = fixture
        if stale is not UNSET:
            field_dict["stale"] = stale

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.eval_case_out_fixture_type_0 import EvalCaseOutFixtureType0
        from ..models.eval_case_out_input import EvalCaseOutInput

        d = dict(src_dict)
        assertions = cast(list[Any], d.pop("assertions"))

        id = d.pop("id")

        input_ = EvalCaseOutInput.from_dict(d.pop("input"))

        name = d.pop("name")

        source = d.pop("source")

        def _parse_source_run_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        source_run_id = _parse_source_run_id(d.pop("source_run_id"))

        suite_id = d.pop("suite_id")

        weight = d.pop("weight")

        def _parse_fixture(data: object) -> Union["EvalCaseOutFixtureType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                fixture_type_0 = EvalCaseOutFixtureType0.from_dict(data)

                return fixture_type_0
            except:  # noqa: E722
                pass
            return cast(Union["EvalCaseOutFixtureType0", None, Unset], data)

        fixture = _parse_fixture(d.pop("fixture", UNSET))

        stale = cast(list[str], d.pop("stale", UNSET))

        eval_case_out = cls(
            assertions=assertions,
            id=id,
            input_=input_,
            name=name,
            source=source,
            source_run_id=source_run_id,
            suite_id=suite_id,
            weight=weight,
            fixture=fixture,
            stale=stale,
        )

        eval_case_out.additional_properties = d
        return eval_case_out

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
