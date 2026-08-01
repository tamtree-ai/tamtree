from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="SeededCaseOut")


@_attrs_define
class SeededCaseOut:
    """What the feed's "add to eval suite" action gives back: the case, and
    the suite it landed in (lazily created on the first catch).

        Attributes:
            case_id (str):
            suite_id (str):
            suite_name (str):
    """

    case_id: str
    suite_id: str
    suite_name: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        case_id = self.case_id

        suite_id = self.suite_id

        suite_name = self.suite_name

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "case_id": case_id,
                "suite_id": suite_id,
                "suite_name": suite_name,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        case_id = d.pop("case_id")

        suite_id = d.pop("suite_id")

        suite_name = d.pop("suite_name")

        seeded_case_out = cls(
            case_id=case_id,
            suite_id=suite_id,
            suite_name=suite_name,
        )

        seeded_case_out.additional_properties = d
        return seeded_case_out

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
