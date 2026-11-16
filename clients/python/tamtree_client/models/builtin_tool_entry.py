from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define

from ..models.builtin_tool_entry_approval_type_0 import BuiltinToolEntryApprovalType0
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
            approval (Union[BuiltinToolEntryApprovalType0, None, Unset]):
    """

    id: BuiltinToolEntryId
    allow_autonomous: Union[Unset, bool] = False
    approval: Union[BuiltinToolEntryApprovalType0, None, Unset] = UNSET

    def to_dict(self) -> dict[str, Any]:
        id = self.id.value

        allow_autonomous = self.allow_autonomous

        approval: Union[None, Unset, str]
        if isinstance(self.approval, Unset):
            approval = UNSET
        elif isinstance(self.approval, BuiltinToolEntryApprovalType0):
            approval = self.approval.value
        else:
            approval = self.approval

        field_dict: dict[str, Any] = {}

        field_dict.update(
            {
                "id": id,
            }
        )
        if allow_autonomous is not UNSET:
            field_dict["allow_autonomous"] = allow_autonomous
        if approval is not UNSET:
            field_dict["approval"] = approval

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        id = BuiltinToolEntryId(d.pop("id"))

        allow_autonomous = d.pop("allow_autonomous", UNSET)

        def _parse_approval(data: object) -> Union[BuiltinToolEntryApprovalType0, None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                approval_type_0 = BuiltinToolEntryApprovalType0(data)

                return approval_type_0
            except:  # noqa: E722
                pass
            return cast(Union[BuiltinToolEntryApprovalType0, None, Unset], data)

        approval = _parse_approval(d.pop("approval", UNSET))

        builtin_tool_entry = cls(
            id=id,
            allow_autonomous=allow_autonomous,
            approval=approval,
        )

        return builtin_tool_entry
