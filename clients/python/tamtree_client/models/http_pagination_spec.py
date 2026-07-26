from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..models.http_pagination_spec_mode import HttpPaginationSpecMode
from ..types import UNSET, Unset

T = TypeVar("T", bound="HttpPaginationSpec")


@_attrs_define
class HttpPaginationSpec:
    """How to walk past the first page (§17.3).

    `max_pages` is capped at `MAX_PAGES_CAP` by the schema rather than clamped at
    runtime: a spec asking for more is refused where the author can see it, not
    silently truncated on a server they cannot inspect.

        Attributes:
            cursor_param (Union[None, Unset, str]):
            cursor_path (Union[None, Unset, str]):
            max_pages (Union[Unset, int]):  Default: 10.
            mode (Union[Unset, HttpPaginationSpecMode]):  Default: HttpPaginationSpecMode.NONE.
            offset_param (Union[None, Unset, str]):
            page_param (Union[None, Unset, str]):
            page_size (Union[Unset, int]):  Default: 100.
            size_param (Union[None, Unset, str]):
            start_page (Union[Unset, int]):  Default: 1.
    """

    cursor_param: Union[None, Unset, str] = UNSET
    cursor_path: Union[None, Unset, str] = UNSET
    max_pages: Union[Unset, int] = 10
    mode: Union[Unset, HttpPaginationSpecMode] = HttpPaginationSpecMode.NONE
    offset_param: Union[None, Unset, str] = UNSET
    page_param: Union[None, Unset, str] = UNSET
    page_size: Union[Unset, int] = 100
    size_param: Union[None, Unset, str] = UNSET
    start_page: Union[Unset, int] = 1

    def to_dict(self) -> dict[str, Any]:
        cursor_param: Union[None, Unset, str]
        if isinstance(self.cursor_param, Unset):
            cursor_param = UNSET
        else:
            cursor_param = self.cursor_param

        cursor_path: Union[None, Unset, str]
        if isinstance(self.cursor_path, Unset):
            cursor_path = UNSET
        else:
            cursor_path = self.cursor_path

        max_pages = self.max_pages

        mode: Union[Unset, str] = UNSET
        if not isinstance(self.mode, Unset):
            mode = self.mode.value

        offset_param: Union[None, Unset, str]
        if isinstance(self.offset_param, Unset):
            offset_param = UNSET
        else:
            offset_param = self.offset_param

        page_param: Union[None, Unset, str]
        if isinstance(self.page_param, Unset):
            page_param = UNSET
        else:
            page_param = self.page_param

        page_size = self.page_size

        size_param: Union[None, Unset, str]
        if isinstance(self.size_param, Unset):
            size_param = UNSET
        else:
            size_param = self.size_param

        start_page = self.start_page

        field_dict: dict[str, Any] = {}

        field_dict.update({})
        if cursor_param is not UNSET:
            field_dict["cursor_param"] = cursor_param
        if cursor_path is not UNSET:
            field_dict["cursor_path"] = cursor_path
        if max_pages is not UNSET:
            field_dict["max_pages"] = max_pages
        if mode is not UNSET:
            field_dict["mode"] = mode
        if offset_param is not UNSET:
            field_dict["offset_param"] = offset_param
        if page_param is not UNSET:
            field_dict["page_param"] = page_param
        if page_size is not UNSET:
            field_dict["page_size"] = page_size
        if size_param is not UNSET:
            field_dict["size_param"] = size_param
        if start_page is not UNSET:
            field_dict["start_page"] = start_page

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)

        def _parse_cursor_param(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        cursor_param = _parse_cursor_param(d.pop("cursor_param", UNSET))

        def _parse_cursor_path(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        cursor_path = _parse_cursor_path(d.pop("cursor_path", UNSET))

        max_pages = d.pop("max_pages", UNSET)

        _mode = d.pop("mode", UNSET)
        mode: Union[Unset, HttpPaginationSpecMode]
        if isinstance(_mode, Unset):
            mode = UNSET
        else:
            mode = HttpPaginationSpecMode(_mode)

        def _parse_offset_param(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        offset_param = _parse_offset_param(d.pop("offset_param", UNSET))

        def _parse_page_param(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        page_param = _parse_page_param(d.pop("page_param", UNSET))

        page_size = d.pop("page_size", UNSET)

        def _parse_size_param(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        size_param = _parse_size_param(d.pop("size_param", UNSET))

        start_page = d.pop("start_page", UNSET)

        http_pagination_spec = cls(
            cursor_param=cursor_param,
            cursor_path=cursor_path,
            max_pages=max_pages,
            mode=mode,
            offset_param=offset_param,
            page_param=page_param,
            page_size=page_size,
            size_param=size_param,
            start_page=start_page,
        )

        return http_pagination_spec
