from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.plan_step_out_default_type_0 import PlanStepOutDefaultType0
from ..models.plan_step_out_how import PlanStepOutHow
from ..models.plan_step_out_mode_type_0 import PlanStepOutModeType0
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.plan_cost_out import PlanCostOut
    from ..models.plan_field_change_out import PlanFieldChangeOut
    from ..models.plan_option_out import PlanOptionOut


T = TypeVar("T", bound="PlanStepOut")


@_attrs_define
class PlanStepOut:
    """One step of the run plan: how it gets its output in this run.

    `how` is the planner's answer (it runs; its pin, a test case's mock, or a
    past run's recorded output stands in; or it is outside the scope).
    `mode` is filled for steps that run and touch the outside world (1.5):
    `live` really sends, `dry_run` builds the request and skips the call,
    `blocked` fails before executing because it can do neither safely.

    Send plan S3: `target` is what a live send of the step reaches, from its
    node's optional `describe_target(params)` (`"POST api.example.com"`,
    `"s3://bucket"`), filled for side-effecting steps that run. `fed_by_dry_run`
    names the running `dry_run` steps that feed this one directly over a data
    edge: its input will be their placeholder, not a real response.

        Attributes:
            how (PlanStepOutHow):
            name (str):
            node_id (str):
            node_type (str):
            changed (Union[Unset, list['PlanFieldChangeOut']]):
            default (Union[None, PlanStepOutDefaultType0, Unset]):
            fed_by_dry_run (Union[Unset, list[str]]):
            from_run_id (Union[None, Unset, str]):
            input_changed (Union[Unset, list[str]]):
            mode (Union[None, PlanStepOutModeType0, Unset]):
            needs_choice (Union[Unset, bool]):  Default: False.
            options (Union[Unset, list['PlanOptionOut']]):
            recorded_cost (Union['PlanCostOut', None, Unset]):
            recorded_dry_run (Union[None, Unset, bool]):
            side_effecting (Union[Unset, bool]):  Default: False.
            target (Union[None, Unset, str]):
    """

    how: PlanStepOutHow
    name: str
    node_id: str
    node_type: str
    changed: Union[Unset, list["PlanFieldChangeOut"]] = UNSET
    default: Union[None, PlanStepOutDefaultType0, Unset] = UNSET
    fed_by_dry_run: Union[Unset, list[str]] = UNSET
    from_run_id: Union[None, Unset, str] = UNSET
    input_changed: Union[Unset, list[str]] = UNSET
    mode: Union[None, PlanStepOutModeType0, Unset] = UNSET
    needs_choice: Union[Unset, bool] = False
    options: Union[Unset, list["PlanOptionOut"]] = UNSET
    recorded_cost: Union["PlanCostOut", None, Unset] = UNSET
    recorded_dry_run: Union[None, Unset, bool] = UNSET
    side_effecting: Union[Unset, bool] = False
    target: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.plan_cost_out import PlanCostOut

        how = self.how.value

        name = self.name

        node_id = self.node_id

        node_type = self.node_type

        changed: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.changed, Unset):
            changed = []
            for changed_item_data in self.changed:
                changed_item = changed_item_data.to_dict()
                changed.append(changed_item)

        default: Union[None, Unset, str]
        if isinstance(self.default, Unset):
            default = UNSET
        elif isinstance(self.default, PlanStepOutDefaultType0):
            default = self.default.value
        else:
            default = self.default

        fed_by_dry_run: Union[Unset, list[str]] = UNSET
        if not isinstance(self.fed_by_dry_run, Unset):
            fed_by_dry_run = self.fed_by_dry_run

        from_run_id: Union[None, Unset, str]
        if isinstance(self.from_run_id, Unset):
            from_run_id = UNSET
        else:
            from_run_id = self.from_run_id

        input_changed: Union[Unset, list[str]] = UNSET
        if not isinstance(self.input_changed, Unset):
            input_changed = self.input_changed

        mode: Union[None, Unset, str]
        if isinstance(self.mode, Unset):
            mode = UNSET
        elif isinstance(self.mode, PlanStepOutModeType0):
            mode = self.mode.value
        else:
            mode = self.mode

        needs_choice = self.needs_choice

        options: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.options, Unset):
            options = []
            for options_item_data in self.options:
                options_item = options_item_data.to_dict()
                options.append(options_item)

        recorded_cost: Union[None, Unset, dict[str, Any]]
        if isinstance(self.recorded_cost, Unset):
            recorded_cost = UNSET
        elif isinstance(self.recorded_cost, PlanCostOut):
            recorded_cost = self.recorded_cost.to_dict()
        else:
            recorded_cost = self.recorded_cost

        recorded_dry_run: Union[None, Unset, bool]
        if isinstance(self.recorded_dry_run, Unset):
            recorded_dry_run = UNSET
        else:
            recorded_dry_run = self.recorded_dry_run

        side_effecting = self.side_effecting

        target: Union[None, Unset, str]
        if isinstance(self.target, Unset):
            target = UNSET
        else:
            target = self.target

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
        if changed is not UNSET:
            field_dict["changed"] = changed
        if default is not UNSET:
            field_dict["default"] = default
        if fed_by_dry_run is not UNSET:
            field_dict["fed_by_dry_run"] = fed_by_dry_run
        if from_run_id is not UNSET:
            field_dict["from_run_id"] = from_run_id
        if input_changed is not UNSET:
            field_dict["input_changed"] = input_changed
        if mode is not UNSET:
            field_dict["mode"] = mode
        if needs_choice is not UNSET:
            field_dict["needs_choice"] = needs_choice
        if options is not UNSET:
            field_dict["options"] = options
        if recorded_cost is not UNSET:
            field_dict["recorded_cost"] = recorded_cost
        if recorded_dry_run is not UNSET:
            field_dict["recorded_dry_run"] = recorded_dry_run
        if side_effecting is not UNSET:
            field_dict["side_effecting"] = side_effecting
        if target is not UNSET:
            field_dict["target"] = target

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.plan_cost_out import PlanCostOut
        from ..models.plan_field_change_out import PlanFieldChangeOut
        from ..models.plan_option_out import PlanOptionOut

        d = dict(src_dict)
        how = PlanStepOutHow(d.pop("how"))

        name = d.pop("name")

        node_id = d.pop("node_id")

        node_type = d.pop("node_type")

        changed = []
        _changed = d.pop("changed", UNSET)
        for changed_item_data in _changed or []:
            changed_item = PlanFieldChangeOut.from_dict(changed_item_data)

            changed.append(changed_item)

        def _parse_default(data: object) -> Union[None, PlanStepOutDefaultType0, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                default_type_0 = PlanStepOutDefaultType0(data)

                return default_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, PlanStepOutDefaultType0, Unset], data)

        default = _parse_default(d.pop("default", UNSET))

        fed_by_dry_run = cast(list[str], d.pop("fed_by_dry_run", UNSET))

        def _parse_from_run_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        from_run_id = _parse_from_run_id(d.pop("from_run_id", UNSET))

        input_changed = cast(list[str], d.pop("input_changed", UNSET))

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

        needs_choice = d.pop("needs_choice", UNSET)

        options = []
        _options = d.pop("options", UNSET)
        for options_item_data in _options or []:
            options_item = PlanOptionOut.from_dict(options_item_data)

            options.append(options_item)

        def _parse_recorded_cost(data: object) -> Union["PlanCostOut", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                recorded_cost_type_0 = PlanCostOut.from_dict(data)

                return recorded_cost_type_0
            except:  # noqa: E722
                pass
            return cast(Union["PlanCostOut", None, Unset], data)

        recorded_cost = _parse_recorded_cost(d.pop("recorded_cost", UNSET))

        def _parse_recorded_dry_run(data: object) -> Union[None, Unset, bool]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, bool], data)

        recorded_dry_run = _parse_recorded_dry_run(d.pop("recorded_dry_run", UNSET))

        side_effecting = d.pop("side_effecting", UNSET)

        def _parse_target(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        target = _parse_target(d.pop("target", UNSET))

        plan_step_out = cls(
            how=how,
            name=name,
            node_id=node_id,
            node_type=node_type,
            changed=changed,
            default=default,
            fed_by_dry_run=fed_by_dry_run,
            from_run_id=from_run_id,
            input_changed=input_changed,
            mode=mode,
            needs_choice=needs_choice,
            options=options,
            recorded_cost=recorded_cost,
            recorded_dry_run=recorded_dry_run,
            side_effecting=side_effecting,
            target=target,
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
