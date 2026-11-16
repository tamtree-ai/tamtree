import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.studio_step_out_error_type_0 import StudioStepOutErrorType0
    from ..models.studio_step_out_findings_type_0_item import StudioStepOutFindingsType0Item
    from ..models.studio_step_out_output_preview_type_0 import StudioStepOutOutputPreviewType0
    from ..models.studio_step_out_ports_type_0 import StudioStepOutPortsType0
    from ..models.studio_step_out_variables_type_0 import StudioStepOutVariablesType0


T = TypeVar("T", bound="StudioStepOut")


@_attrs_define
class StudioStepOut:
    """A step as the run-detail timeline needs it (OB-T5).

    Extends the `/v1` `StepOut` rather than widening it: the public contract is
    frozen, and everything added here is studio chrome.

    Two of these fields are derived, because `run_steps` does not store what the
    UI wants:

    * **`started_at`/`finished_at`** — the table keeps `duration_ms` and no
      timestamps of its own (`record_step` writes the row once, after the step
      is over, so `updated_at` *is* the finish). The start is that finish minus
      the duration, and is `None` when the duration is — a bar whose width was
      never measured must not be drawn.
    * **`model`/`provider`** — read from `usage_ledger`, keyed by the same
      `(run_id, node_id)`. It is the only row that carries *both*: `run_steps`
      has a `model` column (written since the Router-poisoning fix; NULL on
      every row recorded before it) and no `provider` column at all. Reading
      the ledger for the pair keeps old runs rendering exactly as they did.

    S1/S2 add the four fields the run tree is built from. Each is optional, for
    one reason: a run recorded before they shipped has no value to give, and the
    tree must render it degraded rather than refuse to render it or invent a
    zero. `items_in`/`items_out` are `None` for *unmeasured* and `0` for a
    measured nothing, and the tree draws `—` and `0` differently.

    Note what is deliberately **not** here: a child-run id. A sub-flow, a
    crew-as-node and each loop pass share their parent's `run_id` and namespace
    their rows with a dot-terminated prefix (`RunInput.step_prefix`, P4.10), so
    `node_id` on those rows is already the qualified path — `enrich.format`,
    `batch:3.send`. A whole run tree, nesting and all, therefore arrives in one
    response from this one endpoint; there is nothing to link out to and no
    second fetch to make.

        Attributes:
            cost_source (Union[None, str]):
            cost_usd (Union[None, float]):
            duration_ms (Union[None, int]):
            error (Union['StudioStepOutErrorType0', None]):
            finished_at (Union[None, datetime.datetime]):
            items_in (Union[None, int]):
            items_out (Union[None, int]):
            iteration (Union[None, int]):
            logs (Union[None, list[str]]):
            model (Union[None, str]):
            node_id (Union[None, str]):
            node_type (str):
            output_ref (Union[None, str]):
            ports (Union['StudioStepOutPortsType0', None]):
            provider (Union[None, str]):
            started_at (Union[None, datetime.datetime]):
            status (str):
            step_index (int):
            tokens_in (int):
            tokens_out (int):
            variables (Union['StudioStepOutVariablesType0', None]):
            findings (Union[None, Unset, list['StudioStepOutFindingsType0Item']]):
            origin (Union[Unset, str]):  Default: 'executed'.
            output_preview (Union['StudioStepOutOutputPreviewType0', None, Unset]):
            source (Union[None, Unset, str]):
            source_run_id (Union[None, Unset, str]):
            stale (Union[Unset, bool]):  Default: False.
    """

    cost_source: Union[None, str]
    cost_usd: Union[None, float]
    duration_ms: Union[None, int]
    error: Union["StudioStepOutErrorType0", None]
    finished_at: Union[None, datetime.datetime]
    items_in: Union[None, int]
    items_out: Union[None, int]
    iteration: Union[None, int]
    logs: Union[None, list[str]]
    model: Union[None, str]
    node_id: Union[None, str]
    node_type: str
    output_ref: Union[None, str]
    ports: Union["StudioStepOutPortsType0", None]
    provider: Union[None, str]
    started_at: Union[None, datetime.datetime]
    status: str
    step_index: int
    tokens_in: int
    tokens_out: int
    variables: Union["StudioStepOutVariablesType0", None]
    findings: Union[None, Unset, list["StudioStepOutFindingsType0Item"]] = UNSET
    origin: Union[Unset, str] = "executed"
    output_preview: Union["StudioStepOutOutputPreviewType0", None, Unset] = UNSET
    source: Union[None, Unset, str] = UNSET
    source_run_id: Union[None, Unset, str] = UNSET
    stale: Union[Unset, bool] = False
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.studio_step_out_error_type_0 import StudioStepOutErrorType0
        from ..models.studio_step_out_output_preview_type_0 import StudioStepOutOutputPreviewType0
        from ..models.studio_step_out_ports_type_0 import StudioStepOutPortsType0
        from ..models.studio_step_out_variables_type_0 import StudioStepOutVariablesType0

        cost_source: Union[None, str]
        cost_source = self.cost_source

        cost_usd: Union[None, float]
        cost_usd = self.cost_usd

        duration_ms: Union[None, int]
        duration_ms = self.duration_ms

        error: Union[None, dict[str, Any]]
        if isinstance(self.error, StudioStepOutErrorType0):
            error = self.error.to_dict()
        else:
            error = self.error

        finished_at: Union[None, str]
        if isinstance(self.finished_at, datetime.datetime):
            finished_at = self.finished_at.isoformat()
        else:
            finished_at = self.finished_at

        items_in: Union[None, int]
        items_in = self.items_in

        items_out: Union[None, int]
        items_out = self.items_out

        iteration: Union[None, int]
        iteration = self.iteration

        logs: Union[None, list[str]]
        if isinstance(self.logs, list):
            logs = self.logs

        else:
            logs = self.logs

        model: Union[None, str]
        model = self.model

        node_id: Union[None, str]
        node_id = self.node_id

        node_type = self.node_type

        output_ref: Union[None, str]
        output_ref = self.output_ref

        ports: Union[None, dict[str, Any]]
        if isinstance(self.ports, StudioStepOutPortsType0):
            ports = self.ports.to_dict()
        else:
            ports = self.ports

        provider: Union[None, str]
        provider = self.provider

        started_at: Union[None, str]
        if isinstance(self.started_at, datetime.datetime):
            started_at = self.started_at.isoformat()
        else:
            started_at = self.started_at

        status = self.status

        step_index = self.step_index

        tokens_in = self.tokens_in

        tokens_out = self.tokens_out

        variables: Union[None, dict[str, Any]]
        if isinstance(self.variables, StudioStepOutVariablesType0):
            variables = self.variables.to_dict()
        else:
            variables = self.variables

        findings: Union[None, Unset, list[dict[str, Any]]]
        if isinstance(self.findings, Unset):
            findings = UNSET
        elif isinstance(self.findings, list):
            findings = []
            for findings_type_0_item_data in self.findings:
                findings_type_0_item = findings_type_0_item_data.to_dict()
                findings.append(findings_type_0_item)

        else:
            findings = self.findings

        origin = self.origin

        output_preview: Union[None, Unset, dict[str, Any]]
        if isinstance(self.output_preview, Unset):
            output_preview = UNSET
        elif isinstance(self.output_preview, StudioStepOutOutputPreviewType0):
            output_preview = self.output_preview.to_dict()
        else:
            output_preview = self.output_preview

        source: Union[None, Unset, str]
        if isinstance(self.source, Unset):
            source = UNSET
        else:
            source = self.source

        source_run_id: Union[None, Unset, str]
        if isinstance(self.source_run_id, Unset):
            source_run_id = UNSET
        else:
            source_run_id = self.source_run_id

        stale = self.stale

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "cost_source": cost_source,
                "cost_usd": cost_usd,
                "duration_ms": duration_ms,
                "error": error,
                "finished_at": finished_at,
                "items_in": items_in,
                "items_out": items_out,
                "iteration": iteration,
                "logs": logs,
                "model": model,
                "node_id": node_id,
                "node_type": node_type,
                "output_ref": output_ref,
                "ports": ports,
                "provider": provider,
                "started_at": started_at,
                "status": status,
                "step_index": step_index,
                "tokens_in": tokens_in,
                "tokens_out": tokens_out,
                "variables": variables,
            }
        )
        if findings is not UNSET:
            field_dict["findings"] = findings
        if origin is not UNSET:
            field_dict["origin"] = origin
        if output_preview is not UNSET:
            field_dict["output_preview"] = output_preview
        if source is not UNSET:
            field_dict["source"] = source
        if source_run_id is not UNSET:
            field_dict["source_run_id"] = source_run_id
        if stale is not UNSET:
            field_dict["stale"] = stale

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.studio_step_out_error_type_0 import StudioStepOutErrorType0
        from ..models.studio_step_out_findings_type_0_item import StudioStepOutFindingsType0Item
        from ..models.studio_step_out_output_preview_type_0 import StudioStepOutOutputPreviewType0
        from ..models.studio_step_out_ports_type_0 import StudioStepOutPortsType0
        from ..models.studio_step_out_variables_type_0 import StudioStepOutVariablesType0

        d = dict(src_dict)

        def _parse_cost_source(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        cost_source = _parse_cost_source(d.pop("cost_source"))

        def _parse_cost_usd(data: object) -> Union[None, float]:
            if data is None:
                return data
            return cast(Union[None, float], data)

        cost_usd = _parse_cost_usd(d.pop("cost_usd"))

        def _parse_duration_ms(data: object) -> Union[None, int]:
            if data is None:
                return data
            return cast(Union[None, int], data)

        duration_ms = _parse_duration_ms(d.pop("duration_ms"))

        def _parse_error(data: object) -> Union["StudioStepOutErrorType0", None]:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                error_type_0 = StudioStepOutErrorType0.from_dict(data)

                return error_type_0
            except:  # noqa: E722
                pass
            return cast(Union["StudioStepOutErrorType0", None], data)

        error = _parse_error(d.pop("error"))

        def _parse_finished_at(data: object) -> Union[None, datetime.datetime]:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                finished_at_type_0 = isoparse(data)

                return finished_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, datetime.datetime], data)

        finished_at = _parse_finished_at(d.pop("finished_at"))

        def _parse_items_in(data: object) -> Union[None, int]:
            if data is None:
                return data
            return cast(Union[None, int], data)

        items_in = _parse_items_in(d.pop("items_in"))

        def _parse_items_out(data: object) -> Union[None, int]:
            if data is None:
                return data
            return cast(Union[None, int], data)

        items_out = _parse_items_out(d.pop("items_out"))

        def _parse_iteration(data: object) -> Union[None, int]:
            if data is None:
                return data
            return cast(Union[None, int], data)

        iteration = _parse_iteration(d.pop("iteration"))

        def _parse_logs(data: object) -> Union[None, list[str]]:
            if data is None:
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                logs_type_0 = cast(list[str], data)

                return logs_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, list[str]], data)

        logs = _parse_logs(d.pop("logs"))

        def _parse_model(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        model = _parse_model(d.pop("model"))

        def _parse_node_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        node_id = _parse_node_id(d.pop("node_id"))

        node_type = d.pop("node_type")

        def _parse_output_ref(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        output_ref = _parse_output_ref(d.pop("output_ref"))

        def _parse_ports(data: object) -> Union["StudioStepOutPortsType0", None]:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                ports_type_0 = StudioStepOutPortsType0.from_dict(data)

                return ports_type_0
            except:  # noqa: E722
                pass
            return cast(Union["StudioStepOutPortsType0", None], data)

        ports = _parse_ports(d.pop("ports"))

        def _parse_provider(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        provider = _parse_provider(d.pop("provider"))

        def _parse_started_at(data: object) -> Union[None, datetime.datetime]:
            if data is None:
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                started_at_type_0 = isoparse(data)

                return started_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, datetime.datetime], data)

        started_at = _parse_started_at(d.pop("started_at"))

        status = d.pop("status")

        step_index = d.pop("step_index")

        tokens_in = d.pop("tokens_in")

        tokens_out = d.pop("tokens_out")

        def _parse_variables(data: object) -> Union["StudioStepOutVariablesType0", None]:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                variables_type_0 = StudioStepOutVariablesType0.from_dict(data)

                return variables_type_0
            except:  # noqa: E722
                pass
            return cast(Union["StudioStepOutVariablesType0", None], data)

        variables = _parse_variables(d.pop("variables"))

        def _parse_findings(data: object) -> Union[None, Unset, list["StudioStepOutFindingsType0Item"]]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                findings_type_0 = []
                _findings_type_0 = data
                for findings_type_0_item_data in _findings_type_0:
                    findings_type_0_item = StudioStepOutFindingsType0Item.from_dict(findings_type_0_item_data)

                    findings_type_0.append(findings_type_0_item)

                return findings_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, list["StudioStepOutFindingsType0Item"]], data)

        findings = _parse_findings(d.pop("findings", UNSET))

        origin = d.pop("origin", UNSET)

        def _parse_output_preview(data: object) -> Union["StudioStepOutOutputPreviewType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                output_preview_type_0 = StudioStepOutOutputPreviewType0.from_dict(data)

                return output_preview_type_0
            except:  # noqa: E722
                pass
            return cast(Union["StudioStepOutOutputPreviewType0", None, Unset], data)

        output_preview = _parse_output_preview(d.pop("output_preview", UNSET))

        def _parse_source(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        source = _parse_source(d.pop("source", UNSET))

        def _parse_source_run_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        source_run_id = _parse_source_run_id(d.pop("source_run_id", UNSET))

        stale = d.pop("stale", UNSET)

        studio_step_out = cls(
            cost_source=cost_source,
            cost_usd=cost_usd,
            duration_ms=duration_ms,
            error=error,
            finished_at=finished_at,
            items_in=items_in,
            items_out=items_out,
            iteration=iteration,
            logs=logs,
            model=model,
            node_id=node_id,
            node_type=node_type,
            output_ref=output_ref,
            ports=ports,
            provider=provider,
            started_at=started_at,
            status=status,
            step_index=step_index,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            variables=variables,
            findings=findings,
            origin=origin,
            output_preview=output_preview,
            source=source,
            source_run_id=source_run_id,
            stale=stale,
        )

        studio_step_out.additional_properties = d
        return studio_step_out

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
