from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.tool_test_result_output_type_0 import ToolTestResultOutputType0


T = TypeVar("T", bound="ToolTestResult")


@_attrs_define
class ToolTestResult:
    """
    Attributes:
        duration_ms (int):
        ok (bool):
        deduplicated (Union[Unset, bool]):  Default: False.
        error (Union[None, Unset, str]):
        output (Union['ToolTestResultOutputType0', None, Unset]):
    """

    duration_ms: int
    ok: bool
    deduplicated: Union[Unset, bool] = False
    error: Union[None, Unset, str] = UNSET
    output: Union["ToolTestResultOutputType0", None, Unset] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.tool_test_result_output_type_0 import ToolTestResultOutputType0

        duration_ms = self.duration_ms

        ok = self.ok

        deduplicated = self.deduplicated

        error: Union[None, Unset, str]
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        output: Union[None, Unset, dict[str, Any]]
        if isinstance(self.output, Unset):
            output = UNSET
        elif isinstance(self.output, ToolTestResultOutputType0):
            output = self.output.to_dict()
        else:
            output = self.output

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "duration_ms": duration_ms,
                "ok": ok,
            }
        )
        if deduplicated is not UNSET:
            field_dict["deduplicated"] = deduplicated
        if error is not UNSET:
            field_dict["error"] = error
        if output is not UNSET:
            field_dict["output"] = output

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.tool_test_result_output_type_0 import ToolTestResultOutputType0

        d = dict(src_dict)
        duration_ms = d.pop("duration_ms")

        ok = d.pop("ok")

        deduplicated = d.pop("deduplicated", UNSET)

        def _parse_error(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        error = _parse_error(d.pop("error", UNSET))

        def _parse_output(data: object) -> Union["ToolTestResultOutputType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                output_type_0 = ToolTestResultOutputType0.from_dict(data)

                return output_type_0
            except:  # noqa: E722
                pass
            return cast(Union["ToolTestResultOutputType0", None, Unset], data)

        output = _parse_output(d.pop("output", UNSET))

        tool_test_result = cls(
            duration_ms=duration_ms,
            ok=ok,
            deduplicated=deduplicated,
            error=error,
            output=output,
        )

        tool_test_result.additional_properties = d
        return tool_test_result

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
