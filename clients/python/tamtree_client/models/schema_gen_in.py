from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="SchemaGenIn")


@_attrs_define
class SchemaGenIn:
    """
    Attributes:
        code (str):
        language (Union[Unset, str]):  Default: 'python'.
        model_profile (Union[None, Unset, str]):
    """

    code: str
    language: Union[Unset, str] = "python"
    model_profile: Union[None, Unset, str] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        code = self.code

        language = self.language

        model_profile: Union[None, Unset, str]
        if isinstance(self.model_profile, Unset):
            model_profile = UNSET
        else:
            model_profile = self.model_profile

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "code": code,
            }
        )
        if language is not UNSET:
            field_dict["language"] = language
        if model_profile is not UNSET:
            field_dict["model_profile"] = model_profile

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        code = d.pop("code")

        language = d.pop("language", UNSET)

        def _parse_model_profile(data: object) -> Union[None, Unset, str]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(Union[None, Unset, str], data)

        model_profile = _parse_model_profile(d.pop("model_profile", UNSET))

        schema_gen_in = cls(
            code=code,
            language=language,
            model_profile=model_profile,
        )

        schema_gen_in.additional_properties = d
        return schema_gen_in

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
