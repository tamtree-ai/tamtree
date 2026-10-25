from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.poll_sample_out_items_item import PollSampleOutItemsItem
    from ..models.poll_sample_out_run_items_item import PollSampleOutRunItemsItem


T = TypeVar("T", bound="PollSampleOut")


@_attrs_define
class PollSampleOut:
    """What "Fetch sample now" found at the trigger's source, on the draft.

    Attributes:
        items (list['PollSampleOutItemsItem']):
        run_items (list['PollSampleOutRunItemsItem']):
        total (int):
        error (Union[None, Unset, str]):
        filter_error (Union[None, Unset, str]):
        filtered_count (Union[Unset, int]):  Default: 0.
    """

    items: list["PollSampleOutItemsItem"]
    run_items: list["PollSampleOutRunItemsItem"]
    total: int
    error: Union[None, Unset, str] = UNSET
    filter_error: Union[None, Unset, str] = UNSET
    filtered_count: Union[Unset, int] = 0
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        items = []
        for items_item_data in self.items:
            items_item = items_item_data.to_dict()
            items.append(items_item)

        run_items = []
        for run_items_item_data in self.run_items:
            run_items_item = run_items_item_data.to_dict()
            run_items.append(run_items_item)

        total = self.total

        error: Union[None, Unset, str]
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        filter_error: Union[None, Unset, str]
        if isinstance(self.filter_error, Unset):
            filter_error = UNSET
        else:
            filter_error = self.filter_error

        filtered_count = self.filtered_count

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "items": items,
                "run_items": run_items,
                "total": total,
            }
        )
        if error is not UNSET:
            field_dict["error"] = error
        if filter_error is not UNSET:
            field_dict["filter_error"] = filter_error
        if filtered_count is not UNSET:
            field_dict["filtered_count"] = filtered_count

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.poll_sample_out_items_item import PollSampleOutItemsItem
        from ..models.poll_sample_out_run_items_item import PollSampleOutRunItemsItem

        d = dict(src_dict)
        items = []
        _items = d.pop("items")
        for items_item_data in _items:
            items_item = PollSampleOutItemsItem.from_dict(items_item_data)

            items.append(items_item)

        run_items = []
        _run_items = d.pop("run_items")
        for run_items_item_data in _run_items:
            run_items_item = PollSampleOutRunItemsItem.from_dict(run_items_item_data)

            run_items.append(run_items_item)

        total = d.pop("total")

        def _parse_error(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        error = _parse_error(d.pop("error", UNSET))

        def _parse_filter_error(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        filter_error = _parse_filter_error(d.pop("filter_error", UNSET))

        filtered_count = d.pop("filtered_count", UNSET)

        poll_sample_out = cls(
            items=items,
            run_items=run_items,
            total=total,
            error=error,
            filter_error=filter_error,
            filtered_count=filtered_count,
        )

        poll_sample_out.additional_properties = d
        return poll_sample_out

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
