from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.eval_case_create_fixture_type_0 import EvalCaseCreateFixtureType0
    from ..models.eval_case_create_input import EvalCaseCreateInput


T = TypeVar("T", bound="EvalCaseCreate")


@_attrs_define
class EvalCaseCreate:
    """
    Attributes:
        assertions (Union[Unset, list[Any]]):
        fixture (Union['EvalCaseCreateFixtureType0', None, Unset]):
        input_ (Union[Unset, EvalCaseCreateInput]):
        name (Union[Unset, str]):  Default: ''.
        source (Union[Unset, str]):  Default: 'manual'.
        weight (Union[Unset, float]):  Default: 1.0.
    """

    assertions: Union[Unset, list[Any]] = UNSET
    fixture: Union["EvalCaseCreateFixtureType0", None, Unset] = UNSET
    input_: Union[Unset, "EvalCaseCreateInput"] = UNSET
    name: Union[Unset, str] = ""
    source: Union[Unset, str] = "manual"
    weight: Union[Unset, float] = 1.0
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.eval_case_create_fixture_type_0 import EvalCaseCreateFixtureType0

        assertions: Union[Unset, list[Any]] = UNSET
        if not isinstance(self.assertions, Unset):
            assertions = self.assertions

        fixture: Union[None, Unset, dict[str, Any]]
        if isinstance(self.fixture, Unset):
            fixture = UNSET
        elif isinstance(self.fixture, EvalCaseCreateFixtureType0):
            fixture = self.fixture.to_dict()
        else:
            fixture = self.fixture

        input_: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.input_, Unset):
            input_ = self.input_.to_dict()

        name = self.name

        source = self.source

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
        if source is not UNSET:
            field_dict["source"] = source
        if weight is not UNSET:
            field_dict["weight"] = weight

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.eval_case_create_fixture_type_0 import EvalCaseCreateFixtureType0
        from ..models.eval_case_create_input import EvalCaseCreateInput

        d = dict(src_dict)
        assertions = cast(list[Any], d.pop("assertions", UNSET))

        def _parse_fixture(data: object) -> Union["EvalCaseCreateFixtureType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                fixture_type_0 = EvalCaseCreateFixtureType0.from_dict(data)

                return fixture_type_0
            except:  # noqa: E722
                pass
            return cast(Union["EvalCaseCreateFixtureType0", None, Unset], data)

        fixture = _parse_fixture(d.pop("fixture", UNSET))

        _input_ = d.pop("input", UNSET)
        input_: Union[Unset, EvalCaseCreateInput]
        if isinstance(_input_, Unset):
            input_ = UNSET
        else:
            input_ = EvalCaseCreateInput.from_dict(_input_)

        name = d.pop("name", UNSET)

        source = d.pop("source", UNSET)

        weight = d.pop("weight", UNSET)

        eval_case_create = cls(
            assertions=assertions,
            fixture=fixture,
            input_=input_,
            name=name,
            source=source,
            weight=weight,
        )

        eval_case_create.additional_properties = d
        return eval_case_create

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
