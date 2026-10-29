from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.flow_out import FlowOut
    from ..models.node_patch_out_node import NodePatchOutNode


T = TypeVar("T", bound="NodePatchOut")


@_attrs_define
class NodePatchOut:
    """
    Attributes:
        flow (FlowOut):
        node (NodePatchOutNode):
        revision_id (Union[None, str]):
    """

    flow: "FlowOut"
    node: "NodePatchOutNode"
    revision_id: Union[None, str]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        flow = self.flow.to_dict()

        node = self.node.to_dict()

        revision_id: Union[None, str]
        revision_id = self.revision_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "flow": flow,
                "node": node,
                "revision_id": revision_id,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.flow_out import FlowOut
        from ..models.node_patch_out_node import NodePatchOutNode

        d = dict(src_dict)
        flow = FlowOut.from_dict(d.pop("flow"))

        node = NodePatchOutNode.from_dict(d.pop("node"))

        def _parse_revision_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        revision_id = _parse_revision_id(d.pop("revision_id"))

        node_patch_out = cls(
            flow=flow,
            node=node,
            revision_id=revision_id,
        )

        node_patch_out.additional_properties = d
        return node_patch_out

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
