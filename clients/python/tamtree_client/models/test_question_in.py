from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="TestQuestionIn")


@_attrs_define
class TestQuestionIn:
    """
    Attributes:
        question (str):
        expected_document_id (Union[None, Unset, str]):
    """

    question: str
    expected_document_id: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        question = self.question

        expected_document_id: Union[None, Unset, str]
        if isinstance(self.expected_document_id, Unset):
            expected_document_id = UNSET
        else:
            expected_document_id = self.expected_document_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "question": question,
            }
        )
        if expected_document_id is not UNSET:
            field_dict["expected_document_id"] = expected_document_id

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        question = d.pop("question")

        def _parse_expected_document_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        expected_document_id = _parse_expected_document_id(d.pop("expected_document_id", UNSET))

        test_question_in = cls(
            question=question,
            expected_document_id=expected_document_id,
        )

        test_question_in.additional_properties = d
        return test_question_in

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
