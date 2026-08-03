from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.search_chunk_out_metadata import SearchChunkOutMetadata


T = TypeVar("T", bound="SearchChunkOut")


@_attrs_define
class SearchChunkOut:
    """
    Attributes:
        dense_rank (Union[None, int]):
        document_id (str):
        document_title (str):
        id (str):
        keyword_rank (Union[None, int]):
        metadata (SearchChunkOutMetadata):
        ord_ (int):
        score (float):
        text (str):
        is_context (Union[Unset, bool]):  Default: False.
        via (Union[Unset, str]):  Default: ''.
        via_entity (Union[Unset, str]):  Default: ''.
    """

    dense_rank: Union[None, int]
    document_id: str
    document_title: str
    id: str
    keyword_rank: Union[None, int]
    metadata: "SearchChunkOutMetadata"
    ord_: int
    score: float
    text: str
    is_context: Union[Unset, bool] = False
    via: Union[Unset, str] = ""
    via_entity: Union[Unset, str] = ""
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        dense_rank: Union[None, int]
        dense_rank = self.dense_rank

        document_id = self.document_id

        document_title = self.document_title

        id = self.id

        keyword_rank: Union[None, int]
        keyword_rank = self.keyword_rank

        metadata = self.metadata.to_dict()

        ord_ = self.ord_

        score = self.score

        text = self.text

        is_context = self.is_context

        via = self.via

        via_entity = self.via_entity

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "dense_rank": dense_rank,
                "document_id": document_id,
                "document_title": document_title,
                "id": id,
                "keyword_rank": keyword_rank,
                "metadata": metadata,
                "ord": ord_,
                "score": score,
                "text": text,
            }
        )
        if is_context is not UNSET:
            field_dict["is_context"] = is_context
        if via is not UNSET:
            field_dict["via"] = via
        if via_entity is not UNSET:
            field_dict["via_entity"] = via_entity

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.search_chunk_out_metadata import SearchChunkOutMetadata

        d = dict(src_dict)

        def _parse_dense_rank(data: object) -> Union[None, int]:
            if data is None:
                return data
            return cast(Union[None, int], data)

        dense_rank = _parse_dense_rank(d.pop("dense_rank"))

        document_id = d.pop("document_id")

        document_title = d.pop("document_title")

        id = d.pop("id")

        def _parse_keyword_rank(data: object) -> Union[None, int]:
            if data is None:
                return data
            return cast(Union[None, int], data)

        keyword_rank = _parse_keyword_rank(d.pop("keyword_rank"))

        metadata = SearchChunkOutMetadata.from_dict(d.pop("metadata"))

        ord_ = d.pop("ord")

        score = d.pop("score")

        text = d.pop("text")

        is_context = d.pop("is_context", UNSET)

        via = d.pop("via", UNSET)

        via_entity = d.pop("via_entity", UNSET)

        search_chunk_out = cls(
            dense_rank=dense_rank,
            document_id=document_id,
            document_title=document_title,
            id=id,
            keyword_rank=keyword_rank,
            metadata=metadata,
            ord_=ord_,
            score=score,
            text=text,
            is_context=is_context,
            via=via,
            via_entity=via_entity,
        )

        search_chunk_out.additional_properties = d
        return search_chunk_out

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
