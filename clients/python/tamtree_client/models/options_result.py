from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.option_out import OptionOut


T = TypeVar("T", bound="OptionsResult")


@_attrs_define
class OptionsResult:
    """
    Attributes:
        options (list['OptionOut']):
        skipped (Union[Unset, int]): Records dropped because they carried no value_key or label_key. Reported rather
            than swallowed: a silently short dropdown is the declarative tier's version of the unauthenticated-request
            problem. Default: 0.
        truncated (Union[Unset, bool]): True when the vendor returned more than 500. Default: False.
    """

    options: list["OptionOut"]
    skipped: Union[Unset, int] = 0
    truncated: Union[Unset, bool] = False
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        options = []
        for options_item_data in self.options:
            options_item = options_item_data.to_dict()
            options.append(options_item)

        skipped = self.skipped

        truncated = self.truncated

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "options": options,
            }
        )
        if skipped is not UNSET:
            field_dict["skipped"] = skipped
        if truncated is not UNSET:
            field_dict["truncated"] = truncated

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.option_out import OptionOut

        d = dict(src_dict)
        options = []
        _options = d.pop("options")
        for options_item_data in _options:
            options_item = OptionOut.from_dict(options_item_data)

            options.append(options_item)

        skipped = d.pop("skipped", UNSET)

        truncated = d.pop("truncated", UNSET)

        options_result = cls(
            options=options,
            skipped=skipped,
            truncated=truncated,
        )

        options_result.additional_properties = d
        return options_result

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
