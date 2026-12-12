from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.answer_citation_out import AnswerCitationOut
    from ..models.kb_search_response import KbSearchResponse


T = TypeVar("T", bound="KbAnswerOut")


@_attrs_define
class KbAnswerOut:
    """
    Attributes:
        answer (str):
        citations (list['AnswerCitationOut']):
        passages (int):
        search (KbSearchResponse):
    """

    answer: str
    citations: list["AnswerCitationOut"]
    passages: int
    search: "KbSearchResponse"
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        answer = self.answer

        citations = []
        for citations_item_data in self.citations:
            citations_item = citations_item_data.to_dict()
            citations.append(citations_item)

        passages = self.passages

        search = self.search.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "answer": answer,
                "citations": citations,
                "passages": passages,
                "search": search,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.answer_citation_out import AnswerCitationOut
        from ..models.kb_search_response import KbSearchResponse

        d = dict(src_dict)
        answer = d.pop("answer")

        citations = []
        _citations = d.pop("citations")
        for citations_item_data in _citations:
            citations_item = AnswerCitationOut.from_dict(citations_item_data)

            citations.append(citations_item)

        passages = d.pop("passages")

        search = KbSearchResponse.from_dict(d.pop("search"))

        kb_answer_out = cls(
            answer=answer,
            citations=citations,
            passages=passages,
            search=search,
        )

        kb_answer_out.additional_properties = d
        return kb_answer_out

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
