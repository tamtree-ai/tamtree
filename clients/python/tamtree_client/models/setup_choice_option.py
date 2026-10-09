from collections.abc import Mapping
from typing import Any, TypeVar, Union

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="SetupChoiceOption")


@_attrs_define
class SetupChoiceOption:
    """
    Attributes:
        label (str):
        value (str):
        description (Union[Unset, str]):  Default: ''.
    """

    label: str
    value: str
    description: Union[Unset, str] = ""

    def to_dict(self) -> dict[str, Any]:
        label = self.label

        value = self.value

        description = self.description

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "label": label,
                "value": value,
            }
        )
        if description is not UNSET:
            field_dict["description"] = description

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        label = d.pop("label")

        value = d.pop("value")

        description = d.pop("description", UNSET)

        setup_choice_option = cls(
            label=label,
            value=value,
            description=description,
        )

        return setup_choice_option
