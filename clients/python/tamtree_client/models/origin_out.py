import datetime
from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

T = TypeVar("T", bound="OriginOut")


@_attrs_define
class OriginOut:
    """
    Attributes:
        imported_at (datetime.datetime):
        install_id (str):
        package_name (str):
        package_version (str):
        slug (str):
    """

    imported_at: datetime.datetime
    install_id: str
    package_name: str
    package_version: str
    slug: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        imported_at = self.imported_at.isoformat()

        install_id = self.install_id

        package_name = self.package_name

        package_version = self.package_version

        slug = self.slug

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "imported_at": imported_at,
                "install_id": install_id,
                "package_name": package_name,
                "package_version": package_version,
                "slug": slug,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        imported_at = isoparse(d.pop("imported_at"))

        install_id = d.pop("install_id")

        package_name = d.pop("package_name")

        package_version = d.pop("package_version")

        slug = d.pop("slug")

        origin_out = cls(
            imported_at=imported_at,
            install_id=install_id,
            package_name=package_name,
            package_version=package_version,
            slug=slug,
        )

        origin_out.additional_properties = d
        return origin_out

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
