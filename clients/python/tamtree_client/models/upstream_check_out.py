import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..types import UNSET, Unset

T = TypeVar("T", bound="UpstreamCheckOut")


@_attrs_define
class UpstreamCheckOut:
    """
    Attributes:
        state (str):
        checked_at (Union[None, Unset, datetime.datetime]):
        imported_commit_sha (Union[None, Unset, str]):
        throttled (Union[Unset, bool]):  Default: False.
        upstream_commit_sha (Union[None, Unset, str]):
    """

    state: str
    checked_at: Union[None, Unset, datetime.datetime] = UNSET
    imported_commit_sha: Union[None, Unset, str] = UNSET
    throttled: Union[Unset, bool] = False
    upstream_commit_sha: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        state = self.state

        checked_at: Union[None, Unset, str]
        if isinstance(self.checked_at, Unset):
            checked_at = UNSET
        elif isinstance(self.checked_at, datetime.datetime):
            checked_at = self.checked_at.isoformat()
        else:
            checked_at = self.checked_at

        imported_commit_sha: Union[None, Unset, str]
        if isinstance(self.imported_commit_sha, Unset):
            imported_commit_sha = UNSET
        else:
            imported_commit_sha = self.imported_commit_sha

        throttled = self.throttled

        upstream_commit_sha: Union[None, Unset, str]
        if isinstance(self.upstream_commit_sha, Unset):
            upstream_commit_sha = UNSET
        else:
            upstream_commit_sha = self.upstream_commit_sha

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "state": state,
            }
        )
        if checked_at is not UNSET:
            field_dict["checked_at"] = checked_at
        if imported_commit_sha is not UNSET:
            field_dict["imported_commit_sha"] = imported_commit_sha
        if throttled is not UNSET:
            field_dict["throttled"] = throttled
        if upstream_commit_sha is not UNSET:
            field_dict["upstream_commit_sha"] = upstream_commit_sha

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        state = d.pop("state")

        def _parse_checked_at(data: object) -> Union[None, Unset, datetime.datetime]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                checked_at_type_0 = isoparse(data)

                return checked_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, datetime.datetime], data)

        checked_at = _parse_checked_at(d.pop("checked_at", UNSET))

        def _parse_imported_commit_sha(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        imported_commit_sha = _parse_imported_commit_sha(d.pop("imported_commit_sha", UNSET))

        throttled = d.pop("throttled", UNSET)

        def _parse_upstream_commit_sha(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        upstream_commit_sha = _parse_upstream_commit_sha(d.pop("upstream_commit_sha", UNSET))

        upstream_check_out = cls(
            state=state,
            checked_at=checked_at,
            imported_commit_sha=imported_commit_sha,
            throttled=throttled,
            upstream_commit_sha=upstream_commit_sha,
        )

        upstream_check_out.additional_properties = d
        return upstream_check_out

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
