from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Literal, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.howto_item import HowtoItem


T = TypeVar("T", bound="HowtoBlock")


@_attrs_define
class HowtoBlock:
    """ "Where to find …" — the ways to get a value the step asks for.

    Attributes:
        items (list['HowtoItem']):
        title (str):
        kind (Union[Literal['howto'], Unset]):  Default: 'howto'.
    """

    items: list["HowtoItem"]
    title: str
    kind: Union[Literal["howto"], Unset] = "howto"

    def to_dict(self) -> dict[str, Any]:
        items = []
        for items_item_data in self.items:
            items_item = items_item_data.to_dict()
            items.append(items_item)

        title = self.title

        kind = self.kind

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "items": items,
                "title": title,
            }
        )
        if kind is not UNSET:
            field_dict["kind"] = kind

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.howto_item import HowtoItem

        d = dict(src_dict)
        items = []
        _items = d.pop("items")
        for items_item_data in _items:
            items_item = HowtoItem.from_dict(items_item_data)

            items.append(items_item)

        title = d.pop("title")

        kind = cast(Union[Literal["howto"], Unset], d.pop("kind", UNSET))
        if kind != "howto" and not isinstance(kind, Unset):
            raise ValueError(f"kind must match const 'howto', got '{kind}'")

        howto_block = cls(
            items=items,
            title=title,
            kind=kind,
        )

        return howto_block
