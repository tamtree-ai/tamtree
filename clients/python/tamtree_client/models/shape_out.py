from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.shape_node_out import ShapeNodeOut


T = TypeVar("T", bound="ShapeOut")


@_attrs_define
class ShapeOut:
    """
    Attributes:
        edges (list[list[int]]):
        kind (str):
        nodes (list['ShapeNodeOut']):
        truncated (bool):
    """

    edges: list[list[int]]
    kind: str
    nodes: list["ShapeNodeOut"]
    truncated: bool
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        edges = []
        for edges_item_data in self.edges:
            edges_item = []
            for edges_item_item_data in edges_item_data:
                edges_item_item: int
                edges_item_item = edges_item_item_data
                edges_item.append(edges_item_item)

            edges.append(edges_item)

        kind = self.kind

        nodes = []
        for nodes_item_data in self.nodes:
            nodes_item = nodes_item_data.to_dict()
            nodes.append(nodes_item)

        truncated = self.truncated

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "edges": edges,
                "kind": kind,
                "nodes": nodes,
                "truncated": truncated,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.shape_node_out import ShapeNodeOut

        d = dict(src_dict)
        edges = []
        _edges = d.pop("edges")
        for edges_item_data in _edges:
            edges_item = []
            _edges_item = edges_item_data
            for edges_item_item_data in _edges_item:

                def _parse_edges_item_item(data: object) -> int:
                    return cast(int, data)

                edges_item_item = _parse_edges_item_item(edges_item_item_data)

                edges_item.append(edges_item_item)

            edges.append(edges_item)

        kind = d.pop("kind")

        nodes = []
        _nodes = d.pop("nodes")
        for nodes_item_data in _nodes:
            nodes_item = ShapeNodeOut.from_dict(nodes_item_data)

            nodes.append(nodes_item)

        truncated = d.pop("truncated")

        shape_out = cls(
            edges=edges,
            kind=kind,
            nodes=nodes,
            truncated=truncated,
        )

        shape_out.additional_properties = d
        return shape_out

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
