from collections.abc import Mapping
from typing import Any, Literal, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="CommandBlock")


@_attrs_define
class CommandBlock:
    """A command to run, copyable. `placeholders` name the parts the user must
    replace (`<region>`, `<profile>`); the UI highlights them and says so, so a
    command is never copied with a placeholder still in it unnoticed.

        Attributes:
            label (str):
            value (str):
            kind (Union[Literal['command'], Unset]):  Default: 'command'.
            note (Union[None, Unset, str]):
            placeholders (Union[Unset, list[str]]):
    """

    label: str
    value: str
    kind: Union[Literal["command"], Unset] = "command"
    note: Union[None, Unset, str] = UNSET
    placeholders: Union[Unset, list[str]] = UNSET

    def to_dict(self) -> dict[str, Any]:
        label = self.label

        value = self.value

        kind = self.kind

        note: Union[None, Unset, str]
        if isinstance(self.note, Unset):
            note = UNSET
        else:
            note = self.note

        placeholders: Union[Unset, list[str]] = UNSET
        if not isinstance(self.placeholders, Unset):
            placeholders = self.placeholders

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "label": label,
                "value": value,
            }
        )
        if kind is not UNSET:
            field_dict["kind"] = kind
        if note is not UNSET:
            field_dict["note"] = note
        if placeholders is not UNSET:
            field_dict["placeholders"] = placeholders

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        label = d.pop("label")

        value = d.pop("value")

        kind = cast(Union[Literal["command"], Unset], d.pop("kind", UNSET))
        if kind != "command" and not isinstance(kind, Unset):
            raise ValueError(f"kind must match const 'command', got '{kind}'")

        def _parse_note(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        note = _parse_note(d.pop("note", UNSET))

        placeholders = cast(list[str], d.pop("placeholders", UNSET))

        command_block = cls(
            label=label,
            value=value,
            kind=kind,
            note=note,
            placeholders=placeholders,
        )

        return command_block
