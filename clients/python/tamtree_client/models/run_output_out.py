from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.run_output_out_ports import RunOutputOutPorts


T = TypeVar("T", bound="RunOutputOut")


@_attrs_define
class RunOutputOut:
    """The run's own assembled output (`runs.output_ref`) — the explicit
    `respond_to_webhook` step if the flow has one, else the last step that
    wrote a doc. `None`/empty ports on a run with no such step (still
    correct: not every flow produces one, and a run still going has none yet).
    Absence of output is not absence of a run, so this is never a 404.

        Attributes:
            output_ref (Union[None, str]):
            ports (RunOutputOutPorts):
    """

    output_ref: Union[None, str]
    ports: "RunOutputOutPorts"
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        output_ref: Union[None, str]
        output_ref = self.output_ref

        ports = self.ports.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "output_ref": output_ref,
                "ports": ports,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.run_output_out_ports import RunOutputOutPorts

        d = dict(src_dict)

        def _parse_output_ref(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        output_ref = _parse_output_ref(d.pop("output_ref"))

        ports = RunOutputOutPorts.from_dict(d.pop("ports"))

        run_output_out = cls(
            output_ref=output_ref,
            ports=ports,
        )

        run_output_out.additional_properties = d
        return run_output_out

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
