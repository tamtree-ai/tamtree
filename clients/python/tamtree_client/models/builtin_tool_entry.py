from collections.abc import Mapping
from typing import Any, TypeVar, Union

from attrs import define as _attrs_define

from ..models.builtin_tool_entry_id import BuiltinToolEntryId
from ..types import UNSET, Unset

T = TypeVar("T", bound="BuiltinToolEntry")


@_attrs_define
class BuiltinToolEntry:
    """One switched-on built-in, as stored. `allow_autonomous` is the same
    per-attachment opt-out of the approval gate a catalog tool carries.

        Attributes:
            id (BuiltinToolEntryId):
            allow_autonomous (Union[Unset, bool]):  Default: False.
    """

    id: BuiltinToolEntryId
    allow_autonomous: Union[Unset, bool] = False

    def to_dict(self) -> dict[str, Any]:
        id = self.id.value

        allow_autonomous = self.allow_autonomous

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "id": id,
            }
        )
        if allow_autonomous is not UNSET:
            field_dict["allow_autonomous"] = allow_autonomous

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        id = BuiltinToolEntryId(d.pop("id"))

        allow_autonomous = d.pop("allow_autonomous", UNSET)

        builtin_tool_entry = cls(
            id=id,
            allow_autonomous=allow_autonomous,
        )

        return builtin_tool_entry
