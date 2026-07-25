from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.node_output_out_ports import NodeOutputOutPorts


T = TypeVar("T", bound="NodeOutputOut")


@_attrs_define
class NodeOutputOut:
    """One node's persisted output: §17.1 items grouped by output port.

    Attributes:
        node_id (str):
        output_ref (Union[None, str]):
        ports (NodeOutputOutPorts):
    """

    node_id: str
    output_ref: Union[None, str]
    ports: "NodeOutputOutPorts"
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        node_id = self.node_id

        output_ref: Union[None, str]
        output_ref = self.output_ref

        ports = self.ports.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "node_id": node_id,
                "output_ref": output_ref,
                "ports": ports,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.node_output_out_ports import NodeOutputOutPorts

        d = dict(src_dict)
        node_id = d.pop("node_id")

        def _parse_output_ref(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        output_ref = _parse_output_ref(d.pop("output_ref"))

        ports = NodeOutputOutPorts.from_dict(d.pop("ports"))

        node_output_out = cls(
            node_id=node_id,
            output_ref=output_ref,
            ports=ports,
        )

        node_output_out.additional_properties = d
        return node_output_out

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
