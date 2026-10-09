import datetime
from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

T = TypeVar("T", bound="DigestKeyOut")


@_attrs_define
class DigestKeyOut:
    """One key waiting in a digest. `key` is shown as given (R3: it can be
    personal data, and it is deleted with the rows); `key_hash` is what
    *Release now* names.

        Attributes:
            count (int):
            first_at (datetime.datetime):
            key (str):
            key_hash (str):
            last_at (datetime.datetime):
            release_at (datetime.datetime):
    """

    count: int
    first_at: datetime.datetime
    key: str
    key_hash: str
    last_at: datetime.datetime
    release_at: datetime.datetime
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        count = self.count

        first_at = self.first_at.isoformat()

        key = self.key

        key_hash = self.key_hash

        last_at = self.last_at.isoformat()

        release_at = self.release_at.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "count": count,
                "first_at": first_at,
                "key": key,
                "key_hash": key_hash,
                "last_at": last_at,
                "release_at": release_at,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        count = d.pop("count")

        first_at = isoparse(d.pop("first_at"))

        key = d.pop("key")

        key_hash = d.pop("key_hash")

        last_at = isoparse(d.pop("last_at"))

        release_at = isoparse(d.pop("release_at"))

        digest_key_out = cls(
            count=count,
            first_at=first_at,
            key=key,
            key_hash=key_hash,
            last_at=last_at,
            release_at=release_at,
        )

        digest_key_out.additional_properties = d
        return digest_key_out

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
