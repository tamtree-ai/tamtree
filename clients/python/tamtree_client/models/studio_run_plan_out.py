from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.plan_gate_out import PlanGateOut
    from ..models.plan_step_out import PlanStepOut


T = TypeVar("T", bound="StudioRunPlanOut")


@_attrs_define
class StudioRunPlanOut:
    """
    Attributes:
        plan (list['PlanStepOut']):
        blocked (Union['PlanGateOut', None, Unset]):
        starts (Union[Unset, list['PlanGateOut']]):
    """

    plan: list["PlanStepOut"]
    blocked: Union["PlanGateOut", None, Unset] = UNSET
    starts: Union[Unset, list["PlanGateOut"]] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.plan_gate_out import PlanGateOut

        plan = []
        for plan_item_data in self.plan:
            plan_item = plan_item_data.to_dict()
            plan.append(plan_item)

        blocked: Union[None, Unset, dict[str, Any]]
        if isinstance(self.blocked, Unset):
            blocked = UNSET
        elif isinstance(self.blocked, PlanGateOut):
            blocked = self.blocked.to_dict()
        else:
            blocked = self.blocked

        starts: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.starts, Unset):
            starts = []
            for starts_item_data in self.starts:
                starts_item = starts_item_data.to_dict()
                starts.append(starts_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "plan": plan,
            }
        )
        if blocked is not UNSET:
            field_dict["blocked"] = blocked
        if starts is not UNSET:
            field_dict["starts"] = starts

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.plan_gate_out import PlanGateOut
        from ..models.plan_step_out import PlanStepOut

        d = dict(src_dict)
        plan = []
        _plan = d.pop("plan")
        for plan_item_data in _plan:
            plan_item = PlanStepOut.from_dict(plan_item_data)

            plan.append(plan_item)

        def _parse_blocked(data: object) -> Union["PlanGateOut", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                blocked_type_0 = PlanGateOut.from_dict(data)

                return blocked_type_0
            except:  # noqa: E722
                pass
            return cast(Union["PlanGateOut", None, Unset], data)

        blocked = _parse_blocked(d.pop("blocked", UNSET))

        starts = []
        _starts = d.pop("starts", UNSET)
        for starts_item_data in _starts or []:
            starts_item = PlanGateOut.from_dict(starts_item_data)

            starts.append(starts_item)

        studio_run_plan_out = cls(
            plan=plan,
            blocked=blocked,
            starts=starts,
        )

        studio_run_plan_out.additional_properties = d
        return studio_run_plan_out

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
