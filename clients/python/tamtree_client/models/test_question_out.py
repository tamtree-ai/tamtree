import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

T = TypeVar("T", bound="TestQuestionOut")


@_attrs_define
class TestQuestionOut:
    """
    Attributes:
        created_at (datetime.datetime):
        expected_document_id (Union[None, str]):
        expected_document_title (str):
        id (str):
        question (str):
    """

    created_at: datetime.datetime
    expected_document_id: Union[None, str]
    expected_document_title: str
    id: str
    question: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        created_at = self.created_at.isoformat()

        expected_document_id: Union[None, str]
        expected_document_id = self.expected_document_id

        expected_document_title = self.expected_document_title

        id = self.id

        question = self.question

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "created_at": created_at,
                "expected_document_id": expected_document_id,
                "expected_document_title": expected_document_title,
                "id": id,
                "question": question,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        created_at = isoparse(d.pop("created_at"))

        def _parse_expected_document_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        expected_document_id = _parse_expected_document_id(d.pop("expected_document_id"))

        expected_document_title = d.pop("expected_document_title")

        id = d.pop("id")

        question = d.pop("question")

        test_question_out = cls(
            created_at=created_at,
            expected_document_id=expected_document_id,
            expected_document_title=expected_document_title,
            id=id,
            question=question,
        )

        test_question_out.additional_properties = d
        return test_question_out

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
