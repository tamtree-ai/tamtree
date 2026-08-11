import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..types import UNSET, Unset

T = TypeVar("T", bound="SkillSourceOut")


@_attrs_define
class SkillSourceOut:
    """Where a skill came from (D-SK4). Absent on skills created before
    `skill_source_refs` existed, which the client renders as inline.

        Attributes:
            kind (str):
            credential_bound (Union[Unset, bool]):  Default: False.
            credential_name (Union[None, Unset, str]):
            last_checked_at (Union[None, Unset, datetime.datetime]):
            repo_path (Union[None, Unset, str]):
            repo_ref (Union[None, Unset, str]):
            repo_url (Union[None, Unset, str]):
            upstream_state (Union[Unset, str]):  Default: 'unknown'.
    """

    kind: str
    credential_bound: Union[Unset, bool] = False
    credential_name: Union[None, Unset, str] = UNSET
    last_checked_at: Union[None, Unset, datetime.datetime] = UNSET
    repo_path: Union[None, Unset, str] = UNSET
    repo_ref: Union[None, Unset, str] = UNSET
    repo_url: Union[None, Unset, str] = UNSET
    upstream_state: Union[Unset, str] = "unknown"
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        kind = self.kind

        credential_bound = self.credential_bound

        credential_name: Union[None, Unset, str]
        if isinstance(self.credential_name, Unset):
            credential_name = UNSET
        else:
            credential_name = self.credential_name

        last_checked_at: Union[None, Unset, str]
        if isinstance(self.last_checked_at, Unset):
            last_checked_at = UNSET
        elif isinstance(self.last_checked_at, datetime.datetime):
            last_checked_at = self.last_checked_at.isoformat()
        else:
            last_checked_at = self.last_checked_at

        repo_path: Union[None, Unset, str]
        if isinstance(self.repo_path, Unset):
            repo_path = UNSET
        else:
            repo_path = self.repo_path

        repo_ref: Union[None, Unset, str]
        if isinstance(self.repo_ref, Unset):
            repo_ref = UNSET
        else:
            repo_ref = self.repo_ref

        repo_url: Union[None, Unset, str]
        if isinstance(self.repo_url, Unset):
            repo_url = UNSET
        else:
            repo_url = self.repo_url

        upstream_state = self.upstream_state

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "kind": kind,
            }
        )
        if credential_bound is not UNSET:
            field_dict["credential_bound"] = credential_bound
        if credential_name is not UNSET:
            field_dict["credential_name"] = credential_name
        if last_checked_at is not UNSET:
            field_dict["last_checked_at"] = last_checked_at
        if repo_path is not UNSET:
            field_dict["repo_path"] = repo_path
        if repo_ref is not UNSET:
            field_dict["repo_ref"] = repo_ref
        if repo_url is not UNSET:
            field_dict["repo_url"] = repo_url
        if upstream_state is not UNSET:
            field_dict["upstream_state"] = upstream_state

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        kind = d.pop("kind")

        credential_bound = d.pop("credential_bound", UNSET)

        def _parse_credential_name(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        credential_name = _parse_credential_name(d.pop("credential_name", UNSET))

        def _parse_last_checked_at(data: object) -> Union[None, Unset, datetime.datetime]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, str):
                    raise TypeError()
                last_checked_at_type_0 = isoparse(data)

                return last_checked_at_type_0
            except:  # noqa: E722
                pass
            return cast(Union[None, Unset, datetime.datetime], data)

        last_checked_at = _parse_last_checked_at(d.pop("last_checked_at", UNSET))

        def _parse_repo_path(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        repo_path = _parse_repo_path(d.pop("repo_path", UNSET))

        def _parse_repo_ref(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        repo_ref = _parse_repo_ref(d.pop("repo_ref", UNSET))

        def _parse_repo_url(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        repo_url = _parse_repo_url(d.pop("repo_url", UNSET))

        upstream_state = d.pop("upstream_state", UNSET)

        skill_source_out = cls(
            kind=kind,
            credential_bound=credential_bound,
            credential_name=credential_name,
            last_checked_at=last_checked_at,
            repo_path=repo_path,
            repo_ref=repo_ref,
            repo_url=repo_url,
            upstream_state=upstream_state,
        )

        skill_source_out.additional_properties = d
        return skill_source_out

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
