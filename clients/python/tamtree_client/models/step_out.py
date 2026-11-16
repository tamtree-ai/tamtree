from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.step_out_error_type_0 import StepOutErrorType0
    from ..models.step_out_findings_type_0_item import StepOutFindingsType0Item
    from ..models.step_out_output_preview_type_0 import StepOutOutputPreviewType0
    from ..models.step_out_variables_type_0 import StepOutVariablesType0


T = TypeVar("T", bound="StepOut")


@_attrs_define
class StepOut:
    """
    Attributes:
        duration_ms (Union[None, int]):
        error (Union['StepOutErrorType0', None]):
        node_id (Union[None, str]):
        node_type (str):
        output_ref (Union[None, str]):
        status (str):
        step_index (int):
        findings (Union[None, Unset, list['StepOutFindingsType0Item']]):
        logs (Union[None, Unset, list[str]]):
        output_preview (Union['StepOutOutputPreviewType0', None, Unset]):
        variables (Union['StepOutVariablesType0', None, Unset]):
    """

    duration_ms: Union[None, int]
    error: Union["StepOutErrorType0", None]
    node_id: Union[None, str]
    node_type: str
    output_ref: Union[None, str]
    status: str
    step_index: int
    findings: Union[None, Unset, list["StepOutFindingsType0Item"]] = UNSET
    logs: Union[None, Unset, list[str]] = UNSET
    output_preview: Union["StepOutOutputPreviewType0", None, Unset] = UNSET
    variables: Union["StepOutVariablesType0", None, Unset] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.step_out_error_type_0 import StepOutErrorType0
        from ..models.step_out_output_preview_type_0 import StepOutOutputPreviewType0
        from ..models.step_out_variables_type_0 import StepOutVariablesType0

        duration_ms: Union[None, int]
        duration_ms = self.duration_ms

        error: Union[None, dict[str, Any]]
        if isinstance(self.error, StepOutErrorType0):
            error = self.error.to_dict()
        else:
            error = self.error

        node_id: Union[None, str]
        node_id = self.node_id

        node_type = self.node_type

        output_ref: Union[None, str]
        output_ref = self.output_ref

        status = self.status

        step_index = self.step_index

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

        logs: Union[None, Unset, list[str]]
        if isinstance(self.logs, Unset):
            logs = UNSET
        elif isinstance(self.logs, list):
            logs = self.logs

        else:
            logs = self.logs

        output_preview: Union[None, Unset, dict[str, Any]]
        if isinstance(self.output_preview, Unset):
            output_preview = UNSET
        elif isinstance(self.output_preview, StepOutOutputPreviewType0):
            output_preview = self.output_preview.to_dict()
        else:
            output_preview = self.output_preview

        variables: Union[None, Unset, dict[str, Any]]
        if isinstance(self.variables, Unset):
            variables = UNSET
        elif isinstance(self.variables, StepOutVariablesType0):
            variables = self.variables.to_dict()
        else:
            variables = self.variables

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "duration_ms": duration_ms,
                "error": error,
                "node_id": node_id,
                "node_type": node_type,
                "output_ref": output_ref,
                "status": status,
                "step_index": step_index,
            }
        )
        if findings is not UNSET:
            field_dict["findings"] = findings
        if logs is not UNSET:
            field_dict["logs"] = logs
        if output_preview is not UNSET:
            field_dict["output_preview"] = output_preview
        if variables is not UNSET:
            field_dict["variables"] = variables

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.step_out_error_type_0 import StepOutErrorType0
        from ..models.step_out_findings_type_0_item import StepOutFindingsType0Item
        from ..models.step_out_output_preview_type_0 import StepOutOutputPreviewType0
        from ..models.step_out_variables_type_0 import StepOutVariablesType0

        d = dict(src_dict)

        def _parse_duration_ms(data: object) -> Union[None, int]:
            if data is None:
                return data
            return cast(Union[None, int], data)

        duration_ms = _parse_duration_ms(d.pop("duration_ms"))

        def _parse_error(data: object) -> Union["StepOutErrorType0", None]:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                error_type_0 = StepOutErrorType0.from_dict(data)

                return error_type_0
            except:  # noqa: E722
                pass
            return cast(Union["StepOutErrorType0", None], data)

        error = _parse_error(d.pop("error"))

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

        status = d.pop("status")

        step_index = d.pop("step_index")

        def _parse_findings(data: object) -> Union[None, Unset, list["StepOutFindingsType0Item"]]:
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
                    findings_type_0_item = StepOutFindingsType0Item.from_dict(findings_type_0_item_data)

                    findings_type_0.append(findings_type_0_item)

                return findings_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, list["StepOutFindingsType0Item"]], data)

        findings = _parse_findings(d.pop("findings", UNSET))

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

        def _parse_output_preview(data: object) -> Union["StepOutOutputPreviewType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                output_preview_type_0 = StepOutOutputPreviewType0.from_dict(data)

                return output_preview_type_0
            except:  # noqa: E722
                pass
            return cast(Union["StepOutOutputPreviewType0", None, Unset], data)

        output_preview = _parse_output_preview(d.pop("output_preview", UNSET))

        def _parse_variables(data: object) -> Union["StepOutVariablesType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                variables_type_0 = StepOutVariablesType0.from_dict(data)

                return variables_type_0
            except:  # noqa: E722
                pass
            return cast(Union["StepOutVariablesType0", None, Unset], data)

        variables = _parse_variables(d.pop("variables", UNSET))

        step_out = cls(
            duration_ms=duration_ms,
            error=error,
            node_id=node_id,
            node_type=node_type,
            output_ref=output_ref,
            status=status,
            step_index=step_index,
            findings=findings,
            logs=logs,
            output_preview=output_preview,
            variables=variables,
        )

        step_out.additional_properties = d
        return step_out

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
