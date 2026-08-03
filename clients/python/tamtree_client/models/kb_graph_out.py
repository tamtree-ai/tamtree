from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.graph_entity_out import GraphEntityOut
    from ..models.graph_relation_out import GraphRelationOut


T = TypeVar("T", bound="KbGraphOut")


@_attrs_define
class KbGraphOut:
    """
    Attributes:
        entities (list['GraphEntityOut']):
        relations (list['GraphRelationOut']):
        total_entities (int):
    """

    entities: list["GraphEntityOut"]
    relations: list["GraphRelationOut"]
    total_entities: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        entities = []
        for entities_item_data in self.entities:
            entities_item = entities_item_data.to_dict()
            entities.append(entities_item)

        relations = []
        for relations_item_data in self.relations:
            relations_item = relations_item_data.to_dict()
            relations.append(relations_item)

        total_entities = self.total_entities

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "entities": entities,
                "relations": relations,
                "total_entities": total_entities,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.graph_entity_out import GraphEntityOut
        from ..models.graph_relation_out import GraphRelationOut

        d = dict(src_dict)
        entities = []
        _entities = d.pop("entities")
        for entities_item_data in _entities:
            entities_item = GraphEntityOut.from_dict(entities_item_data)

            entities.append(entities_item)

        relations = []
        _relations = d.pop("relations")
        for relations_item_data in _relations:
            relations_item = GraphRelationOut.from_dict(relations_item_data)

            relations.append(relations_item)

        total_entities = d.pop("total_entities")

        kb_graph_out = cls(
            entities=entities,
            relations=relations,
            total_entities=total_entities,
        )

        kb_graph_out.additional_properties = d
        return kb_graph_out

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
