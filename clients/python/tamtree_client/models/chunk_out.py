from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.chunk_out_metadata import ChunkOutMetadata


T = TypeVar("T", bound="ChunkOut")


@_attrs_define
class ChunkOut:
    """
    Attributes:
        id (str):
        metadata (ChunkOutMetadata):
        ord_ (int):
        text (str):
    """

    id: str
    metadata: "ChunkOutMetadata"
    ord_: int
    text: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        metadata = self.metadata.to_dict()

        ord_ = self.ord_

        text = self.text

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "metadata": metadata,
                "ord": ord_,
                "text": text,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.chunk_out_metadata import ChunkOutMetadata

        d = dict(src_dict)
        id = d.pop("id")

        metadata = ChunkOutMetadata.from_dict(d.pop("metadata"))

        ord_ = d.pop("ord")

        text = d.pop("text")

        chunk_out = cls(
            id=id,
            metadata=metadata,
            ord_=ord_,
            text=text,
        )

        chunk_out.additional_properties = d
        return chunk_out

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
