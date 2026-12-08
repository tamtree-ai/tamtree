import datetime
from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..types import UNSET, Unset

T = TypeVar("T", bound="PolicyVersionOut")


@_attrs_define
class PolicyVersionOut:
    """One row of a policy's history. `content_md` is carried only by the
    single-version read — a history list is a table of contents, and policy
    bodies are unbounded markdown.

        Attributes:
            created_at (datetime.datetime):
            id (str):
            is_active (bool):
            version (int):
            content_md (Union[None, Unset, str]):
    """

    created_at: datetime.datetime
    id: str
    is_active: bool
    version: int
    content_md: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        created_at = self.created_at.isoformat()

        id = self.id

        is_active = self.is_active

        version = self.version

        content_md: Union[None, Unset, str]
        if isinstance(self.content_md, Unset):
            content_md = UNSET
        else:
            content_md = self.content_md

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "created_at": created_at,
                "id": id,
                "is_active": is_active,
                "version": version,
            }
        )
        if content_md is not UNSET:
            field_dict["content_md"] = content_md

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        created_at = isoparse(d.pop("created_at"))

        id = d.pop("id")

        is_active = d.pop("is_active")

        version = d.pop("version")

        def _parse_content_md(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        content_md = _parse_content_md(d.pop("content_md", UNSET))

        policy_version_out = cls(
            created_at=created_at,
            id=id,
            is_active=is_active,
            version=version,
            content_md=content_md,
        )

        policy_version_out.additional_properties = d
        return policy_version_out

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
