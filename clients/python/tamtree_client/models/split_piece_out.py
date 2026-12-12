from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="SplitPieceOut")


@_attrs_define
class SplitPieceOut:
    """
    Attributes:
        ord_ (int):
        text (str):
        tokens (int):
        headings_path (Union[Unset, list[str]]):
        page (Union[None, Unset, int]):
    """

    ord_: int
    text: str
    tokens: int
    headings_path: Union[Unset, list[str]] = UNSET
    page: Union[None, Unset, int] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        ord_ = self.ord_

        text = self.text

        tokens = self.tokens

        headings_path: Union[Unset, list[str]] = UNSET
        if not isinstance(self.headings_path, Unset):
            headings_path = self.headings_path

        page: Union[None, Unset, int]
        if isinstance(self.page, Unset):
            page = UNSET
        else:
            page = self.page

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "ord": ord_,
                "text": text,
                "tokens": tokens,
            }
        )
        if headings_path is not UNSET:
            field_dict["headings_path"] = headings_path
        if page is not UNSET:
            field_dict["page"] = page

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        ord_ = d.pop("ord")

        text = d.pop("text")

        tokens = d.pop("tokens")

        headings_path = cast(list[str], d.pop("headings_path", UNSET))

        def _parse_page(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        page = _parse_page(d.pop("page", UNSET))

        split_piece_out = cls(
            ord_=ord_,
            text=text,
            tokens=tokens,
            headings_path=headings_path,
            page=page,
        )

        split_piece_out.additional_properties = d
        return split_piece_out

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
