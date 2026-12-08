from collections.abc import Mapping
from typing import Any, Literal, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="SeedFromRunKeepConfigType1")


@_attrs_define
class SeedFromRunKeepConfigType1:
    """ """

    additional_properties: dict[str, Union[Literal["all"], list[str]]] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        field_dict: dict[str, Any] = {}
        for prop_name, prop in self.additional_properties.items():
            if isinstance(prop, list):
                field_dict[prop_name] = prop

            else:
                field_dict[prop_name] = prop

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        seed_from_run_keep_config_type_1 = cls()

        additional_properties = {}
        for prop_name, prop_dict in d.items():

            def _parse_additional_property(data: object) -> Union[Literal["all"], list[str]]:
                additional_property_type_0 = cast(Literal["all"], data)
                if additional_property_type_0 != "all":
                    raise ValueError(
                        f"AdditionalProperty_type_0 must match const 'all', got '{additional_property_type_0}'"
                    )
                return additional_property_type_0
                if not isinstance(data, list):
                    raise TypeError()
                additional_property_type_1 = cast(list[str], data)

                return additional_property_type_1

            additional_property = _parse_additional_property(prop_dict)

            additional_properties[prop_name] = additional_property

        seed_from_run_keep_config_type_1.additional_properties = additional_properties
        return seed_from_run_keep_config_type_1

    @property
    def additional_keys(self) -> list[str]:
        return list(self.additional_properties.keys())

    def __getitem__(self, key: str) -> Union[Literal["all"], list[str]]:
        return self.additional_properties[key]

    def __setitem__(self, key: str, value: Union[Literal["all"], list[str]]) -> None:
        self.additional_properties[key] = value

    def __delitem__(self, key: str) -> None:
        del self.additional_properties[key]

    def __contains__(self, key: str) -> bool:
        return key in self.additional_properties
