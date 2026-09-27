from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="CatalogAuthorOut")


@_attrs_define
class CatalogAuthorOut:
    """
    Attributes:
        name (str):
        url (Union[None, str]):
        verified_domain (Union[None, Unset, str]):
    """

    name: str
    url: Union[None, str]
    verified_domain: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        url: Union[None, str]
        url = self.url

        verified_domain: Union[None, Unset, str]
        if isinstance(self.verified_domain, Unset):
            verified_domain = UNSET
        else:
            verified_domain = self.verified_domain

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "name": name,
                "url": url,
            }
        )
        if verified_domain is not UNSET:
            field_dict["verified_domain"] = verified_domain

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        name = d.pop("name")

        def _parse_url(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        url = _parse_url(d.pop("url"))

        def _parse_verified_domain(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        verified_domain = _parse_verified_domain(d.pop("verified_domain", UNSET))

        catalog_author_out = cls(
            name=name,
            url=url,
            verified_domain=verified_domain,
        )

        catalog_author_out.additional_properties = d
        return catalog_author_out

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
