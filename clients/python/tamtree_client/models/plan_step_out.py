from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.plan_step_out_how import PlanStepOutHow
from ..models.plan_step_out_mode_type_0 import PlanStepOutModeType0
from ..types import UNSET, Unset

T = TypeVar("T", bound="PlanStepOut")


@_attrs_define
class PlanStepOut:
    """One step of the run plan: how it gets its output in this run.

    `how` is the planner's answer (it runs; its pin, a test case's mock, or a
    past run's recorded output stands in; or it is outside the scope).
    `mode` is filled for steps that run and touch the outside world (1.5):
    `live` really sends, `dry_run` builds the request and skips the call,
    `blocked` fails before executing because it can do neither safely.

        Attributes:
            how (PlanStepOutHow):
            name (str):
            node_id (str):
            node_type (str):
            from_run_id (Union[None, Unset, str]):
            mode (Union[None, PlanStepOutModeType0, Unset]):
            side_effecting (Union[Unset, bool]):  Default: False.
    """

    how: PlanStepOutHow
    name: str
    node_id: str
    node_type: str
    from_run_id: Union[None, Unset, str] = UNSET
    mode: Union[None, PlanStepOutModeType0, Unset] = UNSET
    side_effecting: Union[Unset, bool] = False
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        how = self.how.value

        name = self.name

        node_id = self.node_id

        node_type = self.node_type

        from_run_id: Union[None, Unset, str]
        if isinstance(self.from_run_id, Unset):
            from_run_id = UNSET
        else:
            from_run_id = self.from_run_id

        mode: Union[None, Unset, str]
        if isinstance(self.mode, Unset):
            mode = UNSET
        elif isinstance(self.mode, PlanStepOutModeType0):
            mode = self.mode.value
        else:
            mode = self.mode

        side_effecting = self.side_effecting

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "how": how,
                "name": name,
                "node_id": node_id,
                "node_type": node_type,
            }
        )
        if from_run_id is not UNSET:
            field_dict["from_run_id"] = from_run_id
        if mode is not UNSET:
            field_dict["mode"] = mode
        if side_effecting is not UNSET:
            field_dict["side_effecting"] = side_effecting

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        how = PlanStepOutHow(d.pop("how"))

        name = d.pop("name")

        node_id = d.pop("node_id")

        node_type = d.pop("node_type")

        def _parse_from_run_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        from_run_id = _parse_from_run_id(d.pop("from_run_id", UNSET))

        def _parse_mode(data: object) -> Union[None, PlanStepOutModeType0, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                mode_type_0 = PlanStepOutModeType0(data)

                return mode_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, PlanStepOutModeType0, Unset], data)

        mode = _parse_mode(d.pop("mode", UNSET))

        side_effecting = d.pop("side_effecting", UNSET)

        plan_step_out = cls(
            how=how,
            name=name,
            node_id=node_id,
            node_type=node_type,
            from_run_id=from_run_id,
            mode=mode,
            side_effecting=side_effecting,
        )

        plan_step_out.additional_properties = d
        return plan_step_out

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
