import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.edit_lock_holder import EditLockHolder


T = TypeVar("T", bound="EditLockOut")


@_attrs_define
class EditLockOut:
    """Version clarity C2a: who holds a flow's edit lock. `held` says whether
    the *calling* tab does (on the lock routes; on `GET /flows/{id}` it reads
    the `X-Tamtree-Edit-Session` header when one is sent). `stale` means the
    holder stopped renewing: anyone may take over.

        Attributes:
            held (bool):
            acquired_at (Union[None, Unset, datetime.datetime]):
            holder (Union['EditLockHolder', None, Unset]):
            renewed_at (Union[None, Unset, datetime.datetime]):
            stale (Union[Unset, bool]):  Default: False.
    """

    held: bool
    acquired_at: Union[None, Unset, datetime.datetime] = UNSET
    holder: Union["EditLockHolder", None, Unset] = UNSET
    renewed_at: Union[None, Unset, datetime.datetime] = UNSET
    stale: Union[Unset, bool] = False
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.edit_lock_holder import EditLockHolder

        held = self.held

        acquired_at: Union[None, Unset, str]
        if isinstance(self.acquired_at, Unset):
            acquired_at = UNSET
        elif isinstance(self.acquired_at, datetime.datetime):
            acquired_at = self.acquired_at.isoformat()
        else:
            acquired_at = self.acquired_at

        holder: Union[None, Unset, dict[str, Any]]
        if isinstance(self.holder, Unset):
            holder = UNSET
        elif isinstance(self.holder, EditLockHolder):
            holder = self.holder.to_dict()
        else:
            holder = self.holder

        renewed_at: Union[None, Unset, str]
        if isinstance(self.renewed_at, Unset):
            renewed_at = UNSET
        elif isinstance(self.renewed_at, datetime.datetime):
            renewed_at = self.renewed_at.isoformat()
        else:
            renewed_at = self.renewed_at

        stale = self.stale

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "held": held,
            }
        )
        if acquired_at is not UNSET:
            field_dict["acquired_at"] = acquired_at
        if holder is not UNSET:
            field_dict["holder"] = holder
        if renewed_at is not UNSET:
            field_dict["renewed_at"] = renewed_at
        if stale is not UNSET:
            field_dict["stale"] = stale

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.edit_lock_holder import EditLockHolder

        d = dict(src_dict)
        held = d.pop("held")

        def _parse_acquired_at(data: object) -> Union[None, Unset, datetime.datetime]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                acquired_at_type_0 = isoparse(data)

                return acquired_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, datetime.datetime], data)

        acquired_at = _parse_acquired_at(d.pop("acquired_at", UNSET))

        def _parse_holder(data: object) -> Union["EditLockHolder", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                holder_type_0 = EditLockHolder.from_dict(data)

                return holder_type_0
            except:  # noqa: E722
                pass
            return cast(Union["EditLockHolder", None, Unset], data)

        holder = _parse_holder(d.pop("holder", UNSET))

        def _parse_renewed_at(data: object) -> Union[None, Unset, datetime.datetime]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                renewed_at_type_0 = isoparse(data)

                return renewed_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, datetime.datetime], data)

        renewed_at = _parse_renewed_at(d.pop("renewed_at", UNSET))

        stale = d.pop("stale", UNSET)

        edit_lock_out = cls(
            held=held,
            acquired_at=acquired_at,
            holder=holder,
            renewed_at=renewed_at,
            stale=stale,
        )

        edit_lock_out.additional_properties = d
        return edit_lock_out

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
