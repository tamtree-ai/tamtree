import datetime
from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

T = TypeVar("T", bound="ModelPricingOut")


@_attrs_define
class ModelPricingOut:
    """
    Attributes:
        id (str):
        input_per_1k (str):
        model (str):
        output_per_1k (str):
        provider (str):
        source (str):
        updated_at (datetime.datetime):
    """

    id: str
    input_per_1k: str
    model: str
    output_per_1k: str
    provider: str
    source: str
    updated_at: datetime.datetime
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        input_per_1k = self.input_per_1k

        model = self.model

        output_per_1k = self.output_per_1k

        provider = self.provider

        source = self.source

        updated_at = self.updated_at.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "input_per_1k": input_per_1k,
                "model": model,
                "output_per_1k": output_per_1k,
                "provider": provider,
                "source": source,
                "updated_at": updated_at,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        id = d.pop("id")

        input_per_1k = d.pop("input_per_1k")

        model = d.pop("model")

        output_per_1k = d.pop("output_per_1k")

        provider = d.pop("provider")

        source = d.pop("source")

        updated_at = isoparse(d.pop("updated_at"))

        model_pricing_out = cls(
            id=id,
            input_per_1k=input_per_1k,
            model=model,
            output_per_1k=output_per_1k,
            provider=provider,
            source=source,
            updated_at=updated_at,
        )

        model_pricing_out.additional_properties = d
        return model_pricing_out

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
