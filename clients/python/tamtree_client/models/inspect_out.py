from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.preview_record import PreviewRecord
    from ..models.record_column import RecordColumn


T = TypeVar("T", bound="InspectOut")


@_attrs_define
class InspectOut:
    """
    Attributes:
        columns (Union[Unset, list['RecordColumn']]):
        error (Union[None, Unset, str]):
        fingerprint (Union[None, Unset, str]):
        lists (Union[Unset, list[str]]):
        matched (Union[None, Unset, int]):
        preview (Union[Unset, list['PreviewRecord']]):
        selected (Union[None, Unset, str]):
        skipped_filters (Union[Unset, int]):  Default: 0.
    """

    columns: Union[Unset, list["RecordColumn"]] = UNSET
    error: Union[None, Unset, str] = UNSET
    fingerprint: Union[None, Unset, str] = UNSET
    lists: Union[Unset, list[str]] = UNSET
    matched: Union[None, Unset, int] = UNSET
    preview: Union[Unset, list["PreviewRecord"]] = UNSET
    selected: Union[None, Unset, str] = UNSET
    skipped_filters: Union[Unset, int] = 0
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        columns: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.columns, Unset):
            columns = []
            for columns_item_data in self.columns:
                columns_item = columns_item_data.to_dict()
                columns.append(columns_item)

        error: Union[None, Unset, str]
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        fingerprint: Union[None, Unset, str]
        if isinstance(self.fingerprint, Unset):
            fingerprint = UNSET
        else:
            fingerprint = self.fingerprint

        lists: Union[Unset, list[str]] = UNSET
        if not isinstance(self.lists, Unset):
            lists = self.lists

        matched: Union[None, Unset, int]
        if isinstance(self.matched, Unset):
            matched = UNSET
        else:
            matched = self.matched

        preview: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.preview, Unset):
            preview = []
            for preview_item_data in self.preview:
                preview_item = preview_item_data.to_dict()
                preview.append(preview_item)

        selected: Union[None, Unset, str]
        if isinstance(self.selected, Unset):
            selected = UNSET
        else:
            selected = self.selected

        skipped_filters = self.skipped_filters

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if columns is not UNSET:
            field_dict["columns"] = columns
        if error is not UNSET:
            field_dict["error"] = error
        if fingerprint is not UNSET:
            field_dict["fingerprint"] = fingerprint
        if lists is not UNSET:
            field_dict["lists"] = lists
        if matched is not UNSET:
            field_dict["matched"] = matched
        if preview is not UNSET:
            field_dict["preview"] = preview
        if selected is not UNSET:
            field_dict["selected"] = selected
        if skipped_filters is not UNSET:
            field_dict["skipped_filters"] = skipped_filters

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.preview_record import PreviewRecord
        from ..models.record_column import RecordColumn

        d = dict(src_dict)
        columns = []
        _columns = d.pop("columns", UNSET)
        for columns_item_data in _columns or []:
            columns_item = RecordColumn.from_dict(columns_item_data)

            columns.append(columns_item)

        def _parse_error(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        error = _parse_error(d.pop("error", UNSET))

        def _parse_fingerprint(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        fingerprint = _parse_fingerprint(d.pop("fingerprint", UNSET))

        lists = cast(list[str], d.pop("lists", UNSET))

        def _parse_matched(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        matched = _parse_matched(d.pop("matched", UNSET))

        preview = []
        _preview = d.pop("preview", UNSET)
        for preview_item_data in _preview or []:
            preview_item = PreviewRecord.from_dict(preview_item_data)

            preview.append(preview_item)

        def _parse_selected(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        selected = _parse_selected(d.pop("selected", UNSET))

        skipped_filters = d.pop("skipped_filters", UNSET)

        inspect_out = cls(
            columns=columns,
            error=error,
            fingerprint=fingerprint,
            lists=lists,
            matched=matched,
            preview=preview,
            selected=selected,
            skipped_filters=skipped_filters,
        )

        inspect_out.additional_properties = d
        return inspect_out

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
