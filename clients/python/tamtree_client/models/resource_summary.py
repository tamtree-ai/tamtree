from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="ResourceSummary")


@_attrs_define
class ResourceSummary:
    """
    Attributes:
        display_name (str):
        kind (str):
        name (str):
        test_cases (Union[None, Unset, int]):
    """

    display_name: str
    kind: str
    name: str
    test_cases: Union[None, Unset, int] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        display_name = self.display_name

        kind = self.kind

        name = self.name

        test_cases: Union[None, Unset, int]
        if isinstance(self.test_cases, Unset):
            test_cases = UNSET
        else:
            test_cases = self.test_cases

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "display_name": display_name,
                "kind": kind,
                "name": name,
            }
        )
        if test_cases is not UNSET:
            field_dict["test_cases"] = test_cases

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        display_name = d.pop("display_name")

        kind = d.pop("kind")

        name = d.pop("name")

        def _parse_test_cases(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        test_cases = _parse_test_cases(d.pop("test_cases", UNSET))

        resource_summary = cls(
            display_name=display_name,
            kind=kind,
            name=name,
            test_cases=test_cases,
        )

        resource_summary.additional_properties = d
        return resource_summary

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
