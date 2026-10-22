from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.preview_in_fields import PreviewInFields
    from ..models.preview_in_sample_items_type_0_item import PreviewInSampleItemsType0Item


T = TypeVar("T", bound="PreviewIn")


@_attrs_define
class PreviewIn:
    """
    Attributes:
        fields (PreviewInFields):
        item (Union[Unset, int]):  Default: 0.
        run_id (Union[None, Unset, str]):
        sample_items (Union[None, Unset, list['PreviewInSampleItemsType0Item']]):
    """

    fields: "PreviewInFields"
    item: Union[Unset, int] = 0
    run_id: Union[None, Unset, str] = UNSET
    sample_items: Union[None, Unset, list["PreviewInSampleItemsType0Item"]] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        fields = self.fields.to_dict()

        item = self.item

        run_id: Union[None, Unset, str]
        if isinstance(self.run_id, Unset):
            run_id = UNSET
        else:
            run_id = self.run_id

        sample_items: Union[None, Unset, list[dict[str, Any]]]
        if isinstance(self.sample_items, Unset):
            sample_items = UNSET
        elif isinstance(self.sample_items, list):
            sample_items = []
            for sample_items_type_0_item_data in self.sample_items:
                sample_items_type_0_item = sample_items_type_0_item_data.to_dict()
                sample_items.append(sample_items_type_0_item)

        else:
            sample_items = self.sample_items

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "fields": fields,
            }
        )
        if item is not UNSET:
            field_dict["item"] = item
        if run_id is not UNSET:
            field_dict["run_id"] = run_id
        if sample_items is not UNSET:
            field_dict["sample_items"] = sample_items

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.preview_in_fields import PreviewInFields
        from ..models.preview_in_sample_items_type_0_item import PreviewInSampleItemsType0Item

        d = dict(src_dict)
        fields = PreviewInFields.from_dict(d.pop("fields"))

        item = d.pop("item", UNSET)

        def _parse_run_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        run_id = _parse_run_id(d.pop("run_id", UNSET))

        def _parse_sample_items(data: object) -> Union[None, Unset, list["PreviewInSampleItemsType0Item"]]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                sample_items_type_0 = []
                _sample_items_type_0 = data
                for sample_items_type_0_item_data in _sample_items_type_0:
                    sample_items_type_0_item = PreviewInSampleItemsType0Item.from_dict(sample_items_type_0_item_data)

                    sample_items_type_0.append(sample_items_type_0_item)

                return sample_items_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, list["PreviewInSampleItemsType0Item"]], data)

        sample_items = _parse_sample_items(d.pop("sample_items", UNSET))

        preview_in = cls(
            fields=fields,
            item=item,
            run_id=run_id,
            sample_items=sample_items,
        )

        preview_in.additional_properties = d
        return preview_in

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
