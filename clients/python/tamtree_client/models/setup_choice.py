from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define

if TYPE_CHECKING:
    from ..models.setup_choice_option import SetupChoiceOption


T = TypeVar("T", bound="SetupChoice")


@_attrs_define
class SetupChoice:
    """A question a step asks before its guidance can be computed — an AWS role's
    purpose. The chosen value goes to the provider; it is not stored.

        Attributes:
            default (str):
            legend (str):
            options (list['SetupChoiceOption']):
    """

    default: str
    legend: str
    options: list["SetupChoiceOption"]

    def to_dict(self) -> dict[str, Any]:
        default = self.default

        legend = self.legend

        options = []
        for options_item_data in self.options:
            options_item = options_item_data.to_dict()
            options.append(options_item)

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "default": default,
                "legend": legend,
                "options": options,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.setup_choice_option import SetupChoiceOption

        d = dict(src_dict)
        default = d.pop("default")

        legend = d.pop("legend")

        options = []
        _options = d.pop("options")
        for options_item_data in _options:
            options_item = SetupChoiceOption.from_dict(options_item_data)

            options.append(options_item)

        setup_choice = cls(
            default=default,
            legend=legend,
            options=options,
        )

        return setup_choice
