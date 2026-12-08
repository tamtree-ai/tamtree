from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="CatalogFederationOut")


@_attrs_define
class CatalogFederationOut:
    """The catalog's degraded states as a value the frontend switches on, rather
    than something it infers from an empty list. "Off" and "empty" are
    different pages and the user is owed the difference.

        Attributes:
            enabled (bool):
            state (str):
            age_seconds (Union[None, Unset, int]):
            generated_at (Union[None, Unset, str]):
    """

    enabled: bool
    state: str
    age_seconds: Union[None, Unset, int] = UNSET
    generated_at: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        enabled = self.enabled

        state = self.state

        age_seconds: Union[None, Unset, int]
        if isinstance(self.age_seconds, Unset):
            age_seconds = UNSET
        else:
            age_seconds = self.age_seconds

        generated_at: Union[None, Unset, str]
        if isinstance(self.generated_at, Unset):
            generated_at = UNSET
        else:
            generated_at = self.generated_at

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "enabled": enabled,
                "state": state,
            }
        )
        if age_seconds is not UNSET:
            field_dict["age_seconds"] = age_seconds
        if generated_at is not UNSET:
            field_dict["generated_at"] = generated_at

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        enabled = d.pop("enabled")

        state = d.pop("state")

        def _parse_age_seconds(data: object) -> Union[None, Unset, int]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, int], data)

        age_seconds = _parse_age_seconds(d.pop("age_seconds", UNSET))

        def _parse_generated_at(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        generated_at = _parse_generated_at(d.pop("generated_at", UNSET))

        catalog_federation_out = cls(
            enabled=enabled,
            state=state,
            age_seconds=age_seconds,
            generated_at=generated_at,
        )

        catalog_federation_out.additional_properties = d
        return catalog_federation_out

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
