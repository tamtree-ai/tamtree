from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.graph_entity_chunk_out import GraphEntityChunkOut
    from ..models.graph_entity_out import GraphEntityOut


T = TypeVar("T", bound="GraphEntityDetailOut")


@_attrs_define
class GraphEntityDetailOut:
    """
    Attributes:
        chunks (list['GraphEntityChunkOut']):
        entity (GraphEntityOut):
        related (list[str]):
    """

    chunks: list["GraphEntityChunkOut"]
    entity: "GraphEntityOut"
    related: list[str]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        chunks = []
        for chunks_item_data in self.chunks:
            chunks_item = chunks_item_data.to_dict()
            chunks.append(chunks_item)

        entity = self.entity.to_dict()

        related = self.related

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "chunks": chunks,
                "entity": entity,
                "related": related,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.graph_entity_chunk_out import GraphEntityChunkOut
        from ..models.graph_entity_out import GraphEntityOut

        d = dict(src_dict)
        chunks = []
        _chunks = d.pop("chunks")
        for chunks_item_data in _chunks:
            chunks_item = GraphEntityChunkOut.from_dict(chunks_item_data)

            chunks.append(chunks_item)

        entity = GraphEntityOut.from_dict(d.pop("entity"))

        related = cast(list[str], d.pop("related"))

        graph_entity_detail_out = cls(
            chunks=chunks,
            entity=entity,
            related=related,
        )

        graph_entity_detail_out.additional_properties = d
        return graph_entity_detail_out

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
