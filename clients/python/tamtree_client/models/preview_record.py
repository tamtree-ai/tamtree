from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.preview_record_fields import PreviewRecordFields


T = TypeVar("T", bound="PreviewRecord")


@_attrs_define
class PreviewRecord:
    """
    Attributes:
        fields (PreviewRecordFields):
        held (Union[Unset, bool]):  Default: False.
        row (Union[None, Unset, int]):
    """

    fields: "PreviewRecordFields"
    held: Union[Unset, bool] = False
    row: Union[None, Unset, int] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        fields = self.fields.to_dict()

        held = self.held

        row: Union[None, Unset, int]
        if isinstance(self.row, Unset):
            row = UNSET
        else:
            row = self.row

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "fields": fields,
            }
        )
        if held is not UNSET:
            field_dict["held"] = held
        if row is not UNSET:
            field_dict["row"] = row

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.preview_record_fields import PreviewRecordFields

        d = dict(src_dict)
        fields = PreviewRecordFields.from_dict(d.pop("fields"))

        held = d.pop("held", UNSET)

        def _parse_row(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        row = _parse_row(d.pop("row", UNSET))

        preview_record = cls(
            fields=fields,
            held=held,
            row=row,
        )

        preview_record.additional_properties = d
        return preview_record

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
