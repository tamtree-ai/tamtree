from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="PutBudgetV1V1BudgetsPutResponsePutBudgetV1V1BudgetsPut")


@_attrs_define
class PutBudgetV1V1BudgetsPutResponsePutBudgetV1V1BudgetsPut:
    """ """

    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        put_budget_v1v1_budgets_put_response_put_budget_v1v1_budgets_put = cls()

        put_budget_v1v1_budgets_put_response_put_budget_v1v1_budgets_put.additional_properties = d
        return put_budget_v1v1_budgets_put_response_put_budget_v1v1_budgets_put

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
