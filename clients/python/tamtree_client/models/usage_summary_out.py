from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.budget_out import BudgetOut


T = TypeVar("T", bound="UsageSummaryOut")


@_attrs_define
class UsageSummaryOut:
    """
    Attributes:
        budget (Union['BudgetOut', None]):
        cost_estimated (str):
        cost_exact (str):
        cost_usd (str):
        month (str):
        storage_bytes (int):
        tokens_in (int):
        tokens_out (int):
        unpriced_calls (int):
        storage_trash_bytes (Union[Unset, int]):  Default: 0.
    """

    budget: Union["BudgetOut", None]
    cost_estimated: str
    cost_exact: str
    cost_usd: str
    month: str
    storage_bytes: int
    tokens_in: int
    tokens_out: int
    unpriced_calls: int
    storage_trash_bytes: Union[Unset, int] = 0
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.budget_out import BudgetOut

        budget: Union[None, dict[str, Any]]
        if isinstance(self.budget, BudgetOut):
            budget = self.budget.to_dict()
        else:
            budget = self.budget

        cost_estimated = self.cost_estimated

        cost_exact = self.cost_exact

        cost_usd = self.cost_usd

        month = self.month

        storage_bytes = self.storage_bytes

        tokens_in = self.tokens_in

        tokens_out = self.tokens_out

        unpriced_calls = self.unpriced_calls

        storage_trash_bytes = self.storage_trash_bytes

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "budget": budget,
                "cost_estimated": cost_estimated,
                "cost_exact": cost_exact,
                "cost_usd": cost_usd,
                "month": month,
                "storage_bytes": storage_bytes,
                "tokens_in": tokens_in,
                "tokens_out": tokens_out,
                "unpriced_calls": unpriced_calls,
            }
        )
        if storage_trash_bytes is not UNSET:
            field_dict["storage_trash_bytes"] = storage_trash_bytes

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

        cost_estimated = d.pop("cost_estimated")

        cost_exact = d.pop("cost_exact")

        cost_usd = d.pop("cost_usd")

        month = d.pop("month")

        storage_bytes = d.pop("storage_bytes")

        tokens_in = d.pop("tokens_in")

        tokens_out = d.pop("tokens_out")

        unpriced_calls = d.pop("unpriced_calls")

        storage_trash_bytes = d.pop("storage_trash_bytes", UNSET)

        usage_summary_out = cls(
            budget=budget,
            cost_estimated=cost_estimated,
            cost_exact=cost_exact,
            cost_usd=cost_usd,
            month=month,
            storage_bytes=storage_bytes,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            unpriced_calls=unpriced_calls,
            storage_trash_bytes=storage_trash_bytes,
        )

        usage_summary_out.additional_properties = d
        return usage_summary_out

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
