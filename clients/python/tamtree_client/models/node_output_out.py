from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.node_output_out_ports import NodeOutputOutPorts
    from ..models.node_output_out_sent_type_0 import NodeOutputOutSentType0


T = TypeVar("T", bound="NodeOutputOut")


@_attrs_define
class NodeOutputOut:
    """One node's persisted output: §17.1 items grouped by output port.

    Attributes:
        node_id (str):
        output_ref (Union[None, str]):
        ports (NodeOutputOutPorts):
        sent (Union['NodeOutputOutSentType0', None, Unset]):
    """

    node_id: str
    output_ref: Union[None, str]
    ports: "NodeOutputOutPorts"
    sent: Union["NodeOutputOutSentType0", None, Unset] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.node_output_out_sent_type_0 import NodeOutputOutSentType0

        node_id = self.node_id

        output_ref: Union[None, str]
        output_ref = self.output_ref

        ports = self.ports.to_dict()

        sent: Union[None, Unset, dict[str, Any]]
        if isinstance(self.sent, Unset):
            sent = UNSET
        elif isinstance(self.sent, NodeOutputOutSentType0):
            sent = self.sent.to_dict()
        else:
            sent = self.sent

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "node_id": node_id,
                "output_ref": output_ref,
                "ports": ports,
            }
        )
        if sent is not UNSET:
            field_dict["sent"] = sent

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.node_output_out_ports import NodeOutputOutPorts
        from ..models.node_output_out_sent_type_0 import NodeOutputOutSentType0

        d = dict(src_dict)
        node_id = d.pop("node_id")

        def _parse_output_ref(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        output_ref = _parse_output_ref(d.pop("output_ref"))

        ports = NodeOutputOutPorts.from_dict(d.pop("ports"))

        def _parse_sent(data: object) -> Union["NodeOutputOutSentType0", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                sent_type_0 = NodeOutputOutSentType0.from_dict(data)

                return sent_type_0
            except:  # noqa: E722
                pass
            return cast(Union["NodeOutputOutSentType0", None, Unset], data)

        sent = _parse_sent(d.pop("sent", UNSET))

        node_output_out = cls(
            node_id=node_id,
            output_ref=output_ref,
            ports=ports,
            sent=sent,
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
