import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

if TYPE_CHECKING:
    from ..models.install_resource_out import InstallResourceOut


T = TypeVar("T", bound="InstallDetailOut")


@_attrs_define
class InstallDetailOut:
    """
    Attributes:
        created_at (datetime.datetime):
        id (str):
        imported_by_name (Union[None, str]):
        package_name (str):
        package_version (str):
        resource_count (int):
        resources (list['InstallResourceOut']):
        source_kind (str):
        source_ref (Union[None, str]):
    """

    created_at: datetime.datetime
    id: str
    imported_by_name: Union[None, str]
    package_name: str
    package_version: str
    resource_count: int
    resources: list["InstallResourceOut"]
    source_kind: str
    source_ref: Union[None, str]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        created_at = self.created_at.isoformat()

        id = self.id

        imported_by_name: Union[None, str]
        imported_by_name = self.imported_by_name

        package_name = self.package_name

        package_version = self.package_version

        resource_count = self.resource_count

        resources = []
        for resources_item_data in self.resources:
            resources_item = resources_item_data.to_dict()
            resources.append(resources_item)

        source_kind = self.source_kind

        source_ref: Union[None, str]
        source_ref = self.source_ref

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "created_at": created_at,
                "id": id,
                "imported_by_name": imported_by_name,
                "package_name": package_name,
                "package_version": package_version,
                "resource_count": resource_count,
                "resources": resources,
                "source_kind": source_kind,
                "source_ref": source_ref,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.install_resource_out import InstallResourceOut

        d = dict(src_dict)
        created_at = isoparse(d.pop("created_at"))

        id = d.pop("id")

        def _parse_imported_by_name(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        imported_by_name = _parse_imported_by_name(d.pop("imported_by_name"))

        package_name = d.pop("package_name")

        package_version = d.pop("package_version")

        resource_count = d.pop("resource_count")

        resources = []
        _resources = d.pop("resources")
        for resources_item_data in _resources:
            resources_item = InstallResourceOut.from_dict(resources_item_data)

            resources.append(resources_item)

        source_kind = d.pop("source_kind")

        def _parse_source_ref(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        source_ref = _parse_source_ref(d.pop("source_ref"))

        install_detail_out = cls(
            created_at=created_at,
            id=id,
            imported_by_name=imported_by_name,
            package_name=package_name,
            package_version=package_version,
            resource_count=resource_count,
            resources=resources,
            source_kind=source_kind,
            source_ref=source_ref,
        )

        install_detail_out.additional_properties = d
        return install_detail_out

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
