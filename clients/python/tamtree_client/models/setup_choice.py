from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.setup_choice_option import SetupChoiceOption


T = TypeVar("T", bound="SetupChoice")


@_attrs_define
class SetupChoice:
    """A question a step asks before its guidance can be computed — an AWS role's
    purpose. The chosen value goes to the provider.

    With `field`, the choice is also stored in that credential field, and the
    step opens on what was last chosen. The field is one of the spec's own: not
    secret, generated or required, and in no step's `fields` — the choice is
    how it is collected. Without `field`, a choice lasts as long as the page.

        Attributes:
            default (str):
            legend (str):
            options (list['SetupChoiceOption']):
            field (Union[None, Unset, str]):
    """

    default: str
    legend: str
    options: list["SetupChoiceOption"]
    field: Union[None, Unset, str] = UNSET

    def to_dict(self) -> dict[str, Any]:
        default = self.default

        legend = self.legend

        options = []
        for options_item_data in self.options:
            options_item = options_item_data.to_dict()
            options.append(options_item)

        field: Union[None, Unset, str]
        if isinstance(self.field, Unset):
            field = UNSET
        else:
            field = self.field

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "default": default,
                "legend": legend,
                "options": options,
            }
        )
        if field is not UNSET:
            field_dict["field"] = field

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

        def _parse_field(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        field = _parse_field(d.pop("field", UNSET))

        setup_choice = cls(
            default=default,
            legend=legend,
            options=options,
            field=field,
        )

        return setup_choice
