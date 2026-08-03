import datetime
from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

from ..models.policy_out_enforcement import PolicyOutEnforcement

T = TypeVar("T", bound="PolicyOut")


@_attrs_define
class PolicyOut:
    """
    Attributes:
        content_md (str):
        created_at (datetime.datetime):
        enabled (bool):
        enforcement (PolicyOutEnforcement):
        id (str):
        name (str):
        updated_at (datetime.datetime):
        version (int):
    """

    content_md: str
    created_at: datetime.datetime
    enabled: bool
    enforcement: PolicyOutEnforcement
    id: str
    name: str
    updated_at: datetime.datetime
    version: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        content_md = self.content_md

        created_at = self.created_at.isoformat()

        enabled = self.enabled

        enforcement = self.enforcement.value

        id = self.id

        name = self.name

        updated_at = self.updated_at.isoformat()

        version = self.version

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "content_md": content_md,
                "created_at": created_at,
                "enabled": enabled,
                "enforcement": enforcement,
                "id": id,
                "name": name,
                "updated_at": updated_at,
                "version": version,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        content_md = d.pop("content_md")

        created_at = isoparse(d.pop("created_at"))

        enabled = d.pop("enabled")

        enforcement = PolicyOutEnforcement(d.pop("enforcement"))

        id = d.pop("id")

        name = d.pop("name")

        updated_at = isoparse(d.pop("updated_at"))

        version = d.pop("version")

        policy_out = cls(
            content_md=content_md,
            created_at=created_at,
            enabled=enabled,
            enforcement=enforcement,
            id=id,
            name=name,
            updated_at=updated_at,
            version=version,
        )

        policy_out.additional_properties = d
        return policy_out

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
