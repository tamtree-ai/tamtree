from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="InstallResourceOut")


@_attrs_define
class InstallResourceOut:
    """
    Attributes:
        display_name (Union[None, str]):
        exists (bool):
        kind (str):
        resource_id (str):
        slug (str):
    """

    display_name: Union[None, str]
    exists: bool
    kind: str
    resource_id: str
    slug: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        display_name: Union[None, str]
        display_name = self.display_name

        exists = self.exists

        kind = self.kind

        resource_id = self.resource_id

        slug = self.slug

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "display_name": display_name,
                "exists": exists,
                "kind": kind,
                "resource_id": resource_id,
                "slug": slug,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)

        def _parse_display_name(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        display_name = _parse_display_name(d.pop("display_name"))

        exists = d.pop("exists")

        kind = d.pop("kind")

        resource_id = d.pop("resource_id")

        slug = d.pop("slug")

        install_resource_out = cls(
            display_name=display_name,
            exists=exists,
            kind=kind,
            resource_id=resource_id,
            slug=slug,
        )

        install_resource_out.additional_properties = d
        return install_resource_out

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
