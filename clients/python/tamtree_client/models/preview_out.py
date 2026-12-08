from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.preview_out_fields import PreviewOutFields


T = TypeVar("T", bound="PreviewOut")


@_attrs_define
class PreviewOut:
    """
    Attributes:
        fields (Union[Unset, PreviewOutFields]):
        item (Union[Unset, int]):  Default: 0.
        items (Union[Unset, int]):  Default: 0.
    """

    fields: Union[Unset, "PreviewOutFields"] = UNSET
    item: Union[Unset, int] = 0
    items: Union[Unset, int] = 0
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        fields: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.fields, Unset):
            fields = self.fields.to_dict()

        item = self.item

        items = self.items

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if fields is not UNSET:
            field_dict["fields"] = fields
        if item is not UNSET:
            field_dict["item"] = item
        if items is not UNSET:
            field_dict["items"] = items

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.preview_out_fields import PreviewOutFields

        d = dict(src_dict)
        _fields = d.pop("fields", UNSET)
        fields: Union[Unset, PreviewOutFields]
        if isinstance(_fields, Unset):
            fields = UNSET
        else:
            fields = PreviewOutFields.from_dict(_fields)

        item = d.pop("item", UNSET)

        items = d.pop("items", UNSET)

        preview_out = cls(
            fields=fields,
            item=item,
            items=items,
        )

        preview_out.additional_properties = d
        return preview_out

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
