from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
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
    """

    assertions: list[Any]
    id: str
    input_: "EvalCaseOutInput"
    name: str
    source: str
    source_run_id: Union[None, str]
    suite_id: str
    weight: float
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        assertions = self.assertions

        id = self.id

        input_ = self.input_.to_dict()

        name = self.name

        source = self.source

        source_run_id: Union[None, str]
        source_run_id = self.source_run_id

        suite_id = self.suite_id

        weight = self.weight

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

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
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

        eval_case_out = cls(
            assertions=assertions,
            id=id,
            input_=input_,
            name=name,
            source=source,
            source_run_id=source_run_id,
            suite_id=suite_id,
            weight=weight,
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
