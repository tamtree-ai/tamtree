from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.inspect_in_match import InspectInMatch
from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.inspect_in_filters_item import InspectInFiltersItem
    from ..models.inspect_in_location import InspectInLocation
    from ..models.inspect_in_sort_item_type_0 import InspectInSortItemType0


T = TypeVar("T", bound="InspectIn")


@_attrs_define
class InspectIn:
    """
    Attributes:
        credential_id (Union[None, Unset, str]):
        filters (Union[Unset, list['InspectInFiltersItem']]):
        key_column (Union[None, Unset, str]):
        limit (Union[Unset, int]):  Default: 3.
        location (Union[Unset, InspectInLocation]):
        match (Union[Unset, InspectInMatch]):  Default: InspectInMatch.ALL.
        sort (Union[Unset, list[Union['InspectInSortItemType0', str]]]):
        source (Union[Unset, str]):  Default: 'google_sheets'.
    """

    credential_id: Union[None, Unset, str] = UNSET
    filters: Union[Unset, list["InspectInFiltersItem"]] = UNSET
    key_column: Union[None, Unset, str] = UNSET
    limit: Union[Unset, int] = 3
    location: Union[Unset, "InspectInLocation"] = UNSET
    match: Union[Unset, InspectInMatch] = InspectInMatch.ALL
    sort: Union[Unset, list[Union["InspectInSortItemType0", str]]] = UNSET
    source: Union[Unset, str] = "google_sheets"
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.inspect_in_sort_item_type_0 import InspectInSortItemType0

        credential_id: Union[None, Unset, str]
        if isinstance(self.credential_id, Unset):
            credential_id = UNSET
        else:
            credential_id = self.credential_id

        filters: Union[Unset, list[dict[str, Any]]] = UNSET
        if not isinstance(self.filters, Unset):
            filters = []
            for filters_item_data in self.filters:
                filters_item = filters_item_data.to_dict()
                filters.append(filters_item)

        key_column: Union[None, Unset, str]
        if isinstance(self.key_column, Unset):
            key_column = UNSET
        else:
            key_column = self.key_column

        limit = self.limit

        location: Union[Unset, dict[str, Any]] = UNSET
        if not isinstance(self.location, Unset):
            location = self.location.to_dict()

        match: Union[Unset, str] = UNSET
        if not isinstance(self.match, Unset):
            match = self.match.value

        sort: Union[Unset, list[Union[dict[str, Any], str]]] = UNSET
        if not isinstance(self.sort, Unset):
            sort = []
            for sort_item_data in self.sort:
                sort_item: Union[dict[str, Any], str]
                if isinstance(sort_item_data, InspectInSortItemType0):
                    sort_item = sort_item_data.to_dict()
                else:
                    sort_item = sort_item_data
                sort.append(sort_item)

        source = self.source

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if credential_id is not UNSET:
            field_dict["credential_id"] = credential_id
        if filters is not UNSET:
            field_dict["filters"] = filters
        if key_column is not UNSET:
            field_dict["key_column"] = key_column
        if limit is not UNSET:
            field_dict["limit"] = limit
        if location is not UNSET:
            field_dict["location"] = location
        if match is not UNSET:
            field_dict["match"] = match
        if sort is not UNSET:
            field_dict["sort"] = sort
        if source is not UNSET:
            field_dict["source"] = source

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.inspect_in_filters_item import InspectInFiltersItem
        from ..models.inspect_in_location import InspectInLocation
        from ..models.inspect_in_sort_item_type_0 import InspectInSortItemType0

        d = dict(src_dict)

        def _parse_credential_id(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        credential_id = _parse_credential_id(d.pop("credential_id", UNSET))

        filters = []
        _filters = d.pop("filters", UNSET)
        for filters_item_data in _filters or []:
            filters_item = InspectInFiltersItem.from_dict(filters_item_data)

            filters.append(filters_item)

        def _parse_key_column(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        key_column = _parse_key_column(d.pop("key_column", UNSET))

        limit = d.pop("limit", UNSET)

        _location = d.pop("location", UNSET)
        location: Union[Unset, InspectInLocation]
        if isinstance(_location, Unset):
            location = UNSET
        else:
            location = InspectInLocation.from_dict(_location)

        _match = d.pop("match", UNSET)
        match: Union[Unset, InspectInMatch]
        if isinstance(_match, Unset):
            match = UNSET
        else:
            match = InspectInMatch(_match)

        sort = []
        _sort = d.pop("sort", UNSET)
        for sort_item_data in _sort or []:

            def _parse_sort_item(data: object) -> Union["InspectInSortItemType0", str]:
                try:
                    if not isinstance(data, dict):
                        raise TypeError()
                    sort_item_type_0 = InspectInSortItemType0.from_dict(data)

                    return sort_item_type_0
                except:  # noqa: E722
                    pass
                return cast(Union["InspectInSortItemType0", str], data)

            sort_item = _parse_sort_item(sort_item_data)

            sort.append(sort_item)

        source = d.pop("source", UNSET)

        inspect_in = cls(
            credential_id=credential_id,
            filters=filters,
            key_column=key_column,
            limit=limit,
            location=location,
            match=match,
            sort=sort,
            source=source,
        )

        inspect_in.additional_properties = d
        return inspect_in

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
