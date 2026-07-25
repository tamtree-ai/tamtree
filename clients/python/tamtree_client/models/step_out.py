from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.step_out_error_type_0 import StepOutErrorType0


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
    """

    duration_ms: Union[None, int]
    error: Union["StepOutErrorType0", None]
    node_id: Union[None, str]
    node_type: str
    output_ref: Union[None, str]
    status: str
    step_index: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.step_out_error_type_0 import StepOutErrorType0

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

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.step_out_error_type_0 import StepOutErrorType0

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

        step_out = cls(
            duration_ms=duration_ms,
            error=error,
            node_id=node_id,
            node_type=node_type,
            output_ref=output_ref,
            status=status,
            step_index=step_index,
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
