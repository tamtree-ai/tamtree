from collections.abc import Mapping
from typing import Any, Literal, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="TextBlock")


@_attrs_define
class TextBlock:
    """A paragraph. Plain text; a `` `span` `` renders as inline code.

    Attributes:
        body (str):
        kind (Union[Literal['text'], Unset]):  Default: 'text'.
    """

    body: str
    kind: Union[Literal["text"], Unset] = "text"

    def to_dict(self) -> dict[str, Any]:
        body = self.body

        kind = self.kind

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "body": body,
            }
        )
        if kind is not UNSET:
            field_dict["kind"] = kind

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        body = d.pop("body")

        kind = cast(Union[Literal["text"], Unset], d.pop("kind", UNSET))
        if kind != "text" and not isinstance(kind, Unset):
            raise ValueError(f"kind must match const 'text', got '{kind}'")

        text_block = cls(
            body=body,
            kind=kind,
        )

        return text_block
