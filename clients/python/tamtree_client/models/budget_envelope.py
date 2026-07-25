from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.budget_out import BudgetOut


T = TypeVar("T", bound="BudgetEnvelope")


@_attrs_define
class BudgetEnvelope:
    """
    Attributes:
        budget (Union['BudgetOut', None]):
    """

    budget: Union["BudgetOut", None]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.budget_out import BudgetOut

        budget: Union[None, dict[str, Any]]
        if isinstance(self.budget, BudgetOut):
            budget = self.budget.to_dict()
        else:
            budget = self.budget

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "budget": budget,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.budget_out import BudgetOut

        d = dict(src_dict)

        def _parse_budget(data: object) -> Union["BudgetOut", None]:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                budget_type_0 = BudgetOut.from_dict(data)

                return budget_type_0
            except:  # noqa: E722
                pass
            return cast(Union["BudgetOut", None], data)

        budget = _parse_budget(d.pop("budget"))

        budget_envelope = cls(
            budget=budget,
        )

        budget_envelope.additional_properties = d
        return budget_envelope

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
