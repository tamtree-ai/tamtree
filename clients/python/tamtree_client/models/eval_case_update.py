from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.eval_case_update_fixture_type_0 import EvalCaseUpdateFixtureType0
    from ..models.eval_case_update_input_type_0 import EvalCaseUpdateInputType0


T = TypeVar("T", bound="EvalCaseUpdate")


@_attrs_define
class EvalCaseUpdate:
    """
    Attributes:
        assertions (Union[None, Unset, list[Any]]):
        fixture (Union['EvalCaseUpdateFixtureType0', None, Unset]):
        input_ (Union['EvalCaseUpdateInputType0', None, Unset]):
        name (Union[None, Unset, str]):
        weight (Union[None, Unset, float]):
    """

    assertions: Union[None, Unset, list[Any]] = UNSET
    fixture: Union["EvalCaseUpdateFixtureType0", None, Unset] = UNSET
    input_: Union["EvalCaseUpdateInputType0", None, Unset] = UNSET
    name: Union[None, Unset, str] = UNSET
    weight: Union[None, Unset, float] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.eval_case_update_fixture_type_0 import EvalCaseUpdateFixtureType0
        from ..models.eval_case_update_input_type_0 import EvalCaseUpdateInputType0

        assertions: Union[None, Unset, list[Any]]
        if isinstance(self.assertions, Unset):
            assertions = UNSET
        elif isinstance(self.assertions, list):
            assertions = self.assertions

        else:
            assertions = self.assertions

        fixture: Union[None, Unset, dict[str, Any]]
        if isinstance(self.fixture, Unset):
            fixture = UNSET
        elif isinstance(self.fixture, EvalCaseUpdateFixtureType0):
            fixture = self.fixture.to_dict()
        else:
            fixture = self.fixture

        input_: Union[None, Unset, dict[str, Any]]
        if isinstance(self.input_, Unset):
            input_ = UNSET
        elif isinstance(self.input_, EvalCaseUpdateInputType0):
            input_ = self.input_.to_dict()
        else:
            input_ = self.input_

        name: Union[None, Unset, str]
        if isinstance(self.name, Unset):
            name = UNSET
        else:
            name = self.name

        weight: Union[None, Unset, float]
        if isinstance(self.weight, Unset):
            weight = UNSET
        else:
            weight = self.weight

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if assertions is not UNSET:
            field_dict["assertions"] = assertions
        if fixture is not UNSET:
            field_dict["fixture"] = fixture
        if input_ is not UNSET:
            field_dict["input"] = input_
        if name is not UNSET:
            field_dict["name"] = name
        if weight is not UNSET:
            field_dict["weight"] = weight

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.eval_case_update_fixture_type_0 import EvalCaseUpdateFixtureType0
        from ..models.eval_case_update_input_type_0 import EvalCaseUpdateInputType0

        d = dict(src_dict)

        def _parse_assertions(data: object) -> Union[None, Unset, list[Any]]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                assertions_type_0 = cast(list[Any], data)

                return assertions_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, list[Any]], data)

        assertions = _parse_assertions(d.pop("assertions", UNSET))

        def _parse_fixture(data: object) -> Union["EvalCaseUpdateFixtureType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                fixture_type_0 = EvalCaseUpdateFixtureType0.from_dict(data)

                return fixture_type_0
            except:  # noqa: E722
                pass
            return cast(Union["EvalCaseUpdateFixtureType0", None, Unset], data)

        fixture = _parse_fixture(d.pop("fixture", UNSET))

        def _parse_input_(data: object) -> Union["EvalCaseUpdateInputType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                input_type_0 = EvalCaseUpdateInputType0.from_dict(data)

                return input_type_0
            except:  # noqa: E722
                pass
            return cast(Union["EvalCaseUpdateInputType0", None, Unset], data)

        input_ = _parse_input_(d.pop("input", UNSET))

        def _parse_name(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        name = _parse_name(d.pop("name", UNSET))

        def _parse_weight(data: object) -> Union[None, Unset, float]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, float], data)

        weight = _parse_weight(d.pop("weight", UNSET))

        eval_case_update = cls(
            assertions=assertions,
            fixture=fixture,
            input_=input_,
            name=name,
            weight=weight,
        )

        eval_case_update.additional_properties = d
        return eval_case_update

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
