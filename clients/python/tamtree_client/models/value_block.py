from collections.abc import Mapping
from typing import Any, Literal, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..types import UNSET, Unset

T = TypeVar("T", bound="ValueBlock")


@_attrs_define
class ValueBlock:
    """A labelled value the user carries elsewhere — an External ID, a principal.

    Attributes:
        label (str):
        value (str):
        copyable (Union[Unset, bool]):  Default: True.
        kind (Union[Literal['value'], Unset]):  Default: 'value'.
    """

    label: str
    value: str
    copyable: Union[Unset, bool] = True
    kind: Union[Literal["value"], Unset] = "value"

    def to_dict(self) -> dict[str, Any]:
        label = self.label

        value = self.value

        copyable = self.copyable

        kind = self.kind

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "label": label,
                "value": value,
            }
        )
        if copyable is not UNSET:
            field_dict["copyable"] = copyable
        if kind is not UNSET:
            field_dict["kind"] = kind

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        label = d.pop("label")

        value = d.pop("value")

        copyable = d.pop("copyable", UNSET)

        kind = cast(Union[Literal["value"], Unset], d.pop("kind", UNSET))
        if kind != "value" and not isinstance(kind, Unset):
            raise ValueError(f"kind must match const 'value', got '{kind}'")

        value_block = cls(
            label=label,
            value=value,
            copyable=copyable,
            kind=kind,
        )

        return value_block
