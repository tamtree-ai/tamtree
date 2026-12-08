from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.expression_field_preview_status import ExpressionFieldPreviewStatus
from ..types import UNSET, Unset

T = TypeVar("T", bound="ExpressionFieldPreview")


@_attrs_define
class ExpressionFieldPreview:
    """
    Attributes:
        status (ExpressionFieldPreviewStatus):
        message (Union[None, Unset, str]):
        suggestion (Union[None, Unset, str]):
        type_ (Union[None, Unset, str]):
        value (Union[Unset, Any]):
    """

    status: ExpressionFieldPreviewStatus
    message: Union[None, Unset, str] = UNSET
    suggestion: Union[None, Unset, str] = UNSET
    type_: Union[None, Unset, str] = UNSET
    value: Union[Unset, Any] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        status = self.status.value

        message: Union[None, Unset, str]
        if isinstance(self.message, Unset):
            message = UNSET
        else:
            message = self.message

        suggestion: Union[None, Unset, str]
        if isinstance(self.suggestion, Unset):
            suggestion = UNSET
        else:
            suggestion = self.suggestion

        type_: Union[None, Unset, str]
        if isinstance(self.type_, Unset):
            type_ = UNSET
        else:
            type_ = self.type_

        value = self.value

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "status": status,
            }
        )
        if message is not UNSET:
            field_dict["message"] = message
        if suggestion is not UNSET:
            field_dict["suggestion"] = suggestion
        if type_ is not UNSET:
            field_dict["type"] = type_
        if value is not UNSET:
            field_dict["value"] = value

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        status = ExpressionFieldPreviewStatus(d.pop("status"))

        def _parse_message(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        message = _parse_message(d.pop("message", UNSET))

        def _parse_suggestion(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        suggestion = _parse_suggestion(d.pop("suggestion", UNSET))

        def _parse_type_(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        type_ = _parse_type_(d.pop("type", UNSET))

        value = d.pop("value", UNSET)

        expression_field_preview = cls(
            status=status,
            message=message,
            suggestion=suggestion,
            type_=type_,
            value=value,
        )

        expression_field_preview.additional_properties = d
        return expression_field_preview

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
