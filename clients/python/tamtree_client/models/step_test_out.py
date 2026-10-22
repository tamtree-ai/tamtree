from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.step_test_out_status import StepTestOutStatus
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.step_test_out_ports import StepTestOutPorts
    from ..models.step_test_out_sent_type_0 import StepTestOutSentType0
    from ..models.step_test_out_upstream_outputs import StepTestOutUpstreamOutputs
    from ..models.step_test_step_out import StepTestStepOut


T = TypeVar("T", bound="StepTestOut")


@_attrs_define
class StepTestOut:
    """
    Attributes:
        node_id (str):
        status (StepTestOutStatus):
        cost_source (Union[None, Unset, str]):
        cost_usd (Union[None, Unset, float]):
        dry_run (Union[Unset, bool]):  Default: False.
        duration_ms (Union[Unset, int]):  Default: 0.
        error (Union[None, Unset, str]):
        error_field (Union[None, Unset, str]):
        logs (Union[None, Unset, list[str]]):
        pinned (Union[Unset, bool]):  Default: False.
        plan (Union[Unset, list[Any]]):
        ports (Union[Unset, StepTestOutPorts]):
        sent (Union['StepTestOutSentType0', None, Unset]):
        tokens_in (Union[Unset, int]):  Default: 0.
        tokens_out (Union[Unset, int]):  Default: 0.
        upstream (Union[Unset, list['StepTestStepOut']]):
        upstream_outputs (Union[Unset, StepTestOutUpstreamOutputs]):
    """

    node_id: str
    status: StepTestOutStatus
    cost_source: Union[None, Unset, str] = UNSET
    cost_usd: Union[None, Unset, float] = UNSET
    dry_run: Union[Unset, bool] = False
    duration_ms: Union[Unset, int] = 0
    error: Union[None, Unset, str] = UNSET
    error_field: Union[None, Unset, str] = UNSET
    logs: Union[None, Unset, list[str]] = UNSET
    pinned: Union[Unset, bool] = False
    plan: Union[Unset, list[Any]] = UNSET
    ports: Union[Unset, "StepTestOutPorts"] = UNSET
    sent: Union["StepTestOutSentType0", None, Unset] = UNSET
    tokens_in: Union[Unset, int] = 0
    tokens_out: Union[Unset, int] = 0
    upstream: Union[Unset, list["StepTestStepOut"]] = UNSET
    upstream_outputs: Union[Unset, "StepTestOutUpstreamOutputs"] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.step_test_out_sent_type_0 import StepTestOutSentType0

        node_id = self.node_id

        status = self.status.value

        cost_source: Union[None, Unset, str]
        if isinstance(self.cost_source, Unset):
            cost_source = UNSET
        else:
            cost_source = self.cost_source

        cost_usd: Union[None, Unset, float]
        if isinstance(self.cost_usd, Unset):
            cost_usd = UNSET
        else:
            cost_usd = self.cost_usd

        dry_run = self.dry_run

        duration_ms = self.duration_ms

        error: Union[None, Unset, str]
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        error_field: Union[None, Unset, str]
        if isinstance(self.error_field, Unset):
            error_field = UNSET
        else:
            error_field = self.error_field

        logs: Union[None, Unset, list[str]]
        if isinstance(self.logs, Unset):
            logs = UNSET
        elif isinstance(self.logs, list):
            logs = self.logs

        else:
            logs = self.logs

        pinned = self.pinned

        plan: Union[Unset, list[Any]] = UNSET
        if not isinstance(self.plan, Unset):
            plan = self.plan

        ports: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.ports, Unset):
            ports = self.ports.to_dict()

        sent: Union[None, Unset, dict[str, Any]]
        if isinstance(self.sent, Unset):
            sent = UNSET
        elif isinstance(self.sent, StepTestOutSentType0):
            sent = self.sent.to_dict()
        else:
            sent = self.sent

        tokens_in = self.tokens_in

        tokens_out = self.tokens_out

        upstream: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.upstream, Unset):
            upstream = []
            for upstream_item_data in self.upstream:
                upstream_item = upstream_item_data.to_dict()
                upstream.append(upstream_item)

        upstream_outputs: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.upstream_outputs, Unset):
            upstream_outputs = self.upstream_outputs.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "node_id": node_id,
                "status": status,
            }
        )
        if cost_source is not UNSET:
            field_dict["cost_source"] = cost_source
        if cost_usd is not UNSET:
            field_dict["cost_usd"] = cost_usd
        if dry_run is not UNSET:
            field_dict["dry_run"] = dry_run
        if duration_ms is not UNSET:
            field_dict["duration_ms"] = duration_ms
        if error is not UNSET:
            field_dict["error"] = error
        if error_field is not UNSET:
            field_dict["error_field"] = error_field
        if logs is not UNSET:
            field_dict["logs"] = logs
        if pinned is not UNSET:
            field_dict["pinned"] = pinned
        if plan is not UNSET:
            field_dict["plan"] = plan
        if ports is not UNSET:
            field_dict["ports"] = ports
        if sent is not UNSET:
            field_dict["sent"] = sent
        if tokens_in is not UNSET:
            field_dict["tokens_in"] = tokens_in
        if tokens_out is not UNSET:
            field_dict["tokens_out"] = tokens_out
        if upstream is not UNSET:
            field_dict["upstream"] = upstream
        if upstream_outputs is not UNSET:
            field_dict["upstream_outputs"] = upstream_outputs

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.step_test_out_ports import StepTestOutPorts
        from ..models.step_test_out_sent_type_0 import StepTestOutSentType0
        from ..models.step_test_out_upstream_outputs import StepTestOutUpstreamOutputs
        from ..models.step_test_step_out import StepTestStepOut

        d = dict(src_dict)
        node_id = d.pop("node_id")

        status = StepTestOutStatus(d.pop("status"))

        def _parse_cost_source(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        cost_source = _parse_cost_source(d.pop("cost_source", UNSET))

        def _parse_cost_usd(data: object) -> Union[None, Unset, float]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, float], data)

        cost_usd = _parse_cost_usd(d.pop("cost_usd", UNSET))

        dry_run = d.pop("dry_run", UNSET)

        duration_ms = d.pop("duration_ms", UNSET)

        def _parse_error(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        error = _parse_error(d.pop("error", UNSET))

        def _parse_error_field(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        error_field = _parse_error_field(d.pop("error_field", UNSET))

        def _parse_logs(data: object) -> Union[None, Unset, list[str]]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                logs_type_0 = cast(list[str], data)

                return logs_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, list[str]], data)

        logs = _parse_logs(d.pop("logs", UNSET))

        pinned = d.pop("pinned", UNSET)

        plan = cast(list[Any], d.pop("plan", UNSET))

        _ports = d.pop("ports", UNSET)
        ports: Union[Unset, StepTestOutPorts]
        if isinstance(_ports, Unset):
            ports = UNSET
        else:
            ports = StepTestOutPorts.from_dict(_ports)

        def _parse_sent(data: object) -> Union["StepTestOutSentType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                sent_type_0 = StepTestOutSentType0.from_dict(data)

                return sent_type_0
            except:  # noqa: E722
                pass
            return cast(Union["StepTestOutSentType0", None, Unset], data)

        sent = _parse_sent(d.pop("sent", UNSET))

        tokens_in = d.pop("tokens_in", UNSET)

        tokens_out = d.pop("tokens_out", UNSET)

        upstream = []
        _upstream = d.pop("upstream", UNSET)
        for upstream_item_data in _upstream or []:
            upstream_item = StepTestStepOut.from_dict(upstream_item_data)

            upstream.append(upstream_item)

        _upstream_outputs = d.pop("upstream_outputs", UNSET)
        upstream_outputs: Union[Unset, StepTestOutUpstreamOutputs]
        if isinstance(_upstream_outputs, Unset):
            upstream_outputs = UNSET
        else:
            upstream_outputs = StepTestOutUpstreamOutputs.from_dict(_upstream_outputs)

        step_test_out = cls(
            node_id=node_id,
            status=status,
            cost_source=cost_source,
            cost_usd=cost_usd,
            dry_run=dry_run,
            duration_ms=duration_ms,
            error=error,
            error_field=error_field,
            logs=logs,
            pinned=pinned,
            plan=plan,
            ports=ports,
            sent=sent,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            upstream=upstream,
            upstream_outputs=upstream_outputs,
        )

        step_test_out.additional_properties = d
        return step_test_out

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
