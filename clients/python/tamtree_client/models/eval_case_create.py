from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.eval_case_create_input import EvalCaseCreateInput


T = TypeVar("T", bound="EvalCaseCreate")


@_attrs_define
class EvalCaseCreate:
    """
    Attributes:
        assertions (Union[Unset, list[Any]]):
        input_ (Union[Unset, EvalCaseCreateInput]):
        name (Union[Unset, str]):  Default: ''.
        weight (Union[Unset, float]):  Default: 1.0.
    """

    assertions: Union[Unset, list[Any]] = UNSET
    input_: Union[Unset, "EvalCaseCreateInput"] = UNSET
    name: Union[Unset, str] = ""
    weight: Union[Unset, float] = 1.0
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        assertions: Union[Unset, list[Any]] = UNSET
        if not isinstance(self.assertions, Unset):
            assertions = self.assertions

        input_: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.input_, Unset):
            input_ = self.input_.to_dict()

        name = self.name

        weight = self.weight

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if assertions is not UNSET:
            field_dict["assertions"] = assertions
        if input_ is not UNSET:
            field_dict["input"] = input_
        if name is not UNSET:
            field_dict["name"] = name
        if weight is not UNSET:
            field_dict["weight"] = weight

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.eval_case_create_input import EvalCaseCreateInput

        d = dict(src_dict)
        assertions = cast(list[Any], d.pop("assertions", UNSET))

        _input_ = d.pop("input", UNSET)
        input_: Union[Unset, EvalCaseCreateInput]
        if isinstance(_input_, Unset):
            input_ = UNSET
        else:
            input_ = EvalCaseCreateInput.from_dict(_input_)

        name = d.pop("name", UNSET)

        weight = d.pop("weight", UNSET)

        eval_case_create = cls(
            assertions=assertions,
            input_=input_,
            name=name,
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
