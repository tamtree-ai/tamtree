from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="CredentialFieldSpec")


@_attrs_define
class CredentialFieldSpec:
    """
    Attributes:
        label (str):
        name (str):
        default (Union[None, Unset, str]):
        generated (Union[Unset, bool]):  Default: False.
        masked (Union[Unset, bool]):  Default: False.
        placeholder (Union[None, Unset, str]):
        required (Union[Unset, bool]):  Default: True.
        secret (Union[Unset, bool]):  Default: False.
    """

    label: str
    name: str
    default: Union[None, Unset, str] = UNSET
    generated: Union[Unset, bool] = False
    masked: Union[Unset, bool] = False
    placeholder: Union[None, Unset, str] = UNSET
    required: Union[Unset, bool] = True
    secret: Union[Unset, bool] = False
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        label = self.label

        name = self.name

        default: Union[None, Unset, str]
        if isinstance(self.default, Unset):
            default = UNSET
        else:
            default = self.default

        generated = self.generated

        masked = self.masked

        placeholder: Union[None, Unset, str]
        if isinstance(self.placeholder, Unset):
            placeholder = UNSET
        else:
            placeholder = self.placeholder

        required = self.required

        secret = self.secret

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "label": label,
                "name": name,
            }
        )
        if default is not UNSET:
            field_dict["default"] = default
        if generated is not UNSET:
            field_dict["generated"] = generated
        if masked is not UNSET:
            field_dict["masked"] = masked
        if placeholder is not UNSET:
            field_dict["placeholder"] = placeholder
        if required is not UNSET:
            field_dict["required"] = required
        if secret is not UNSET:
            field_dict["secret"] = secret

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        label = d.pop("label")

        name = d.pop("name")

        def _parse_default(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        default = _parse_default(d.pop("default", UNSET))

        generated = d.pop("generated", UNSET)

        masked = d.pop("masked", UNSET)

        def _parse_placeholder(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        placeholder = _parse_placeholder(d.pop("placeholder", UNSET))

        required = d.pop("required", UNSET)

        secret = d.pop("secret", UNSET)

        credential_field_spec = cls(
            label=label,
            name=name,
            default=default,
            generated=generated,
            masked=masked,
            placeholder=placeholder,
            required=required,
            secret=secret,
        )

        credential_field_spec.additional_properties = d
        return credential_field_spec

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
