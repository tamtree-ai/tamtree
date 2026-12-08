from collections.abc import Mapping
from typing import Any, Literal, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="LinkBlock")


@_attrs_define
class LinkBlock:
    """A button that opens `url` in a new tab. `https:` only: a `javascript:` or
    `data:` URL from a contributed provider would be script on Tamtree's page.

        Attributes:
            label (str):
            url (str):
            kind (Union[Literal['link'], Unset]):  Default: 'link'.
            primary (Union[Unset, bool]):  Default: False.
    """

    label: str
    url: str
    kind: Union[Literal["link"], Unset] = "link"
    primary: Union[Unset, bool] = False

    def to_dict(self) -> dict[str, Any]:
        label = self.label

        url = self.url

        kind = self.kind

        primary = self.primary

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "label": label,
                "url": url,
            }
        )
        if kind is not UNSET:
            field_dict["kind"] = kind
        if primary is not UNSET:
            field_dict["primary"] = primary

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        label = d.pop("label")

        url = d.pop("url")

        kind = cast(Union[Literal["link"], Unset], d.pop("kind", UNSET))
        if kind != "link" and not isinstance(kind, Unset):
            raise ValueError(f"kind must match const 'link', got '{kind}'")

        primary = d.pop("primary", UNSET)

        link_block = cls(
            label=label,
            url=url,
            kind=kind,
            primary=primary,
        )

        return link_block
