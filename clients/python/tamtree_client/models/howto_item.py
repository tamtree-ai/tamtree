from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="HowtoItem")


@_attrs_define
class HowtoItem:
    """One way to find a value: where to click, or a command that prints it.

    Attributes:
        body (str):
        title (str):
        command (Union[None, Unset, str]):
        placeholders (Union[Unset, list[str]]):
    """

    body: str
    title: str
    command: Union[None, Unset, str] = UNSET
    placeholders: Union[Unset, list[str]] = UNSET

    def to_dict(self) -> dict[str, Any]:
        body = self.body

        title = self.title

        command: Union[None, Unset, str]
        if isinstance(self.command, Unset):
            command = UNSET
        else:
            command = self.command

        placeholders: Union[Unset, list[str]] = UNSET
        if not isinstance(self.placeholders, Unset):
            placeholders = self.placeholders

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "body": body,
                "title": title,
            }
        )
        if command is not UNSET:
            field_dict["command"] = command
        if placeholders is not UNSET:
            field_dict["placeholders"] = placeholders

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        body = d.pop("body")

        title = d.pop("title")

        def _parse_command(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        command = _parse_command(d.pop("command", UNSET))

        placeholders = cast(list[str], d.pop("placeholders", UNSET))

        howto_item = cls(
            body=body,
            title=title,
            command=command,
            placeholders=placeholders,
        )

        return howto_item
