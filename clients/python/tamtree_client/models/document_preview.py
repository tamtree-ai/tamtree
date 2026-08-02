from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.field_preview import FieldPreview


T = TypeVar("T", bound="DocumentPreview")


@_attrs_define
class DocumentPreview:
    """
    Attributes:
        fields (list['FieldPreview']):
        format_ (str):
        record_count_estimate (int):
    """

    fields: list["FieldPreview"]
    format_: str
    record_count_estimate: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        fields = []
        for fields_item_data in self.fields:
            fields_item = fields_item_data.to_dict()
            fields.append(fields_item)

        format_ = self.format_

        record_count_estimate = self.record_count_estimate

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "fields": fields,
                "format": format_,
                "record_count_estimate": record_count_estimate,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.field_preview import FieldPreview

        d = dict(src_dict)
        fields = []
        _fields = d.pop("fields")
        for fields_item_data in _fields:
            fields_item = FieldPreview.from_dict(fields_item_data)

            fields.append(fields_item)

        format_ = d.pop("format")

        record_count_estimate = d.pop("record_count_estimate")

        document_preview = cls(
            fields=fields,
            format_=format_,
            record_count_estimate=record_count_estimate,
        )

        document_preview.additional_properties = d
        return document_preview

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
