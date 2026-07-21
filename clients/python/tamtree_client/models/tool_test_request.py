from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.tool_test_request_input import ToolTestRequestInput


T = TypeVar("T", bound="ToolTestRequest")


@_attrs_define
class ToolTestRequest:
    """
    Attributes:
        confirm_side_effects (Union[Unset, bool]):  Default: False.
        input_ (Union[Unset, ToolTestRequestInput]):
    """

    confirm_side_effects: Union[Unset, bool] = False
    input_: Union[Unset, "ToolTestRequestInput"] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        confirm_side_effects = self.confirm_side_effects

        input_: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.input_, Unset):
            input_ = self.input_.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if confirm_side_effects is not UNSET:
            field_dict["confirm_side_effects"] = confirm_side_effects
        if input_ is not UNSET:
            field_dict["input"] = input_

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.tool_test_request_input import ToolTestRequestInput

        d = dict(src_dict)
        confirm_side_effects = d.pop("confirm_side_effects", UNSET)

        _input_ = d.pop("input", UNSET)
        input_: Union[Unset, ToolTestRequestInput]
        if isinstance(_input_, Unset):
            input_ = UNSET
        else:
            input_ = ToolTestRequestInput.from_dict(_input_)

        tool_test_request = cls(
            confirm_side_effects=confirm_side_effects,
            input_=input_,
        )

        tool_test_request.additional_properties = d
        return tool_test_request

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
