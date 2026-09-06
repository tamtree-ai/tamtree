from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="ModelPricingCreate")


@_attrs_define
class ModelPricingCreate:
    """T14. `(provider, model)` is the book's key and cannot be edited after the
    fact — a row that names the wrong model is deleted and re-added, because
    renaming one silently re-prices every future call for both names.

        Attributes:
            input_per_1k (Union[float, str]):
            model (str):
            output_per_1k (Union[float, str]):
            provider (str):
    """

    input_per_1k: Union[float, str]
    model: str
    output_per_1k: Union[float, str]
    provider: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        input_per_1k: Union[float, str]
        input_per_1k = self.input_per_1k

        model = self.model

        output_per_1k: Union[float, str]
        output_per_1k = self.output_per_1k

        provider = self.provider

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "input_per_1k": input_per_1k,
                "model": model,
                "output_per_1k": output_per_1k,
                "provider": provider,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)

        def _parse_input_per_1k(data: object) -> Union[float, str]:
            return cast(Union[float, str], data)

        input_per_1k = _parse_input_per_1k(d.pop("input_per_1k"))

        model = d.pop("model")

        def _parse_output_per_1k(data: object) -> Union[float, str]:
            return cast(Union[float, str], data)

        output_per_1k = _parse_output_per_1k(d.pop("output_per_1k"))

        provider = d.pop("provider")

        model_pricing_create = cls(
            input_per_1k=input_per_1k,
            model=model,
            output_per_1k=output_per_1k,
            provider=provider,
        )

        model_pricing_create.additional_properties = d
        return model_pricing_create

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
