from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.test_run_out_plan_item import TestRunOutPlanItem


T = TypeVar("T", bound="TestRunOut")


@_attrs_define
class TestRunOut:
    """
    Attributes:
        plan (list['TestRunOutPlanItem']):
        run_id (str):
        status (str):
    """

    plan: list["TestRunOutPlanItem"]
    run_id: str
    status: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        plan = []
        for plan_item_data in self.plan:
            plan_item = plan_item_data.to_dict()
            plan.append(plan_item)

        run_id = self.run_id

        status = self.status

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "plan": plan,
                "run_id": run_id,
                "status": status,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.test_run_out_plan_item import TestRunOutPlanItem

        d = dict(src_dict)
        plan = []
        _plan = d.pop("plan")
        for plan_item_data in _plan:
            plan_item = TestRunOutPlanItem.from_dict(plan_item_data)

            plan.append(plan_item)

        run_id = d.pop("run_id")

        status = d.pop("status")

        test_run_out = cls(
            plan=plan,
            run_id=run_id,
            status=status,
        )

        test_run_out.additional_properties = d
        return test_run_out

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
