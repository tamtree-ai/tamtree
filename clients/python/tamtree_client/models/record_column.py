from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..models.record_column_type import RecordColumnType
from ..types import UNSET, Unset

T = TypeVar("T", bound="RecordColumn")


@_attrs_define
class RecordColumn:
    """One column, as the source can tell it. `choices` are the values a
    column allows when the source knows them (a sheet's dropdown validation),
    which is what lets the editor offer `TODO / DONE` instead of a text box.

        Attributes:
            name (str):
            choices (Union[None, Unset, list[str]]):
            type_ (Union[Unset, RecordColumnType]):  Default: RecordColumnType.TEXT.
    """

    name: str
    choices: Union[None, Unset, list[str]] = UNSET
    type_: Union[Unset, RecordColumnType] = RecordColumnType.TEXT

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        choices: Union[None, Unset, list[str]]
        if isinstance(self.choices, Unset):
            choices = UNSET
        elif isinstance(self.choices, list):
            choices = self.choices

        else:
            choices = self.choices

        type_: Union[Unset, str] = UNSET
        if not isinstance(self.type_, Unset):
            type_ = self.type_.value

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "name": name,
            }
        )
        if choices is not UNSET:
            field_dict["choices"] = choices
        if type_ is not UNSET:
            field_dict["type"] = type_

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        name = d.pop("name")

        def _parse_choices(data: object) -> Union[None, Unset, list[str]]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                choices_type_0 = cast(list[str], data)

                return choices_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, list[str]], data)

        choices = _parse_choices(d.pop("choices", UNSET))

        _type_ = d.pop("type", UNSET)
        type_: Union[Unset, RecordColumnType]
        if isinstance(_type_, Unset):
            type_ = UNSET
        else:
            type_ = RecordColumnType(_type_)

        record_column = cls(
            name=name,
            choices=choices,
            type_=type_,
        )

        return record_column
