import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

T = TypeVar("T", bound="FeedbackOut")


@_attrs_define
class FeedbackOut:
    """
    Attributes:
        comment (str):
        created_at (datetime.datetime):
        id (str):
        rating (int):
        run_id (str):
        seeded_case_id (Union[None, str]):
    """

    comment: str
    created_at: datetime.datetime
    id: str
    rating: int
    run_id: str
    seeded_case_id: Union[None, str]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        comment = self.comment

        created_at = self.created_at.isoformat()

        id = self.id

        rating = self.rating

        run_id = self.run_id

        seeded_case_id: Union[None, str]
        seeded_case_id = self.seeded_case_id

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "comment": comment,
                "created_at": created_at,
                "id": id,
                "rating": rating,
                "run_id": run_id,
                "seeded_case_id": seeded_case_id,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        comment = d.pop("comment")

        created_at = isoparse(d.pop("created_at"))

        id = d.pop("id")

        rating = d.pop("rating")

        run_id = d.pop("run_id")

        def _parse_seeded_case_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        seeded_case_id = _parse_seeded_case_id(d.pop("seeded_case_id"))

        feedback_out = cls(
            comment=comment,
            created_at=created_at,
            id=id,
            rating=rating,
            run_id=run_id,
            seeded_case_id=seeded_case_id,
        )

        feedback_out.additional_properties = d
        return feedback_out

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
