import datetime
from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

T = TypeVar("T", bound="UnpricedModel")


@_attrs_define
class UnpricedModel:
    """T15: a `(provider, model)` pair that spent tokens nothing could price.

    Not a `model_pricing` row — the opposite, a hole in the book, read back off
    `usage_ledger`. It is what turns "add a price row" from advice into a list.

        Attributes:
            calls (int):
            last_seen_at (datetime.datetime):
            model (str):
            provider (str):
            tokens_in (int):
            tokens_out (int):
    """

    calls: int
    last_seen_at: datetime.datetime
    model: str
    provider: str
    tokens_in: int
    tokens_out: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        calls = self.calls

        last_seen_at = self.last_seen_at.isoformat()

        model = self.model

        provider = self.provider

        tokens_in = self.tokens_in

        tokens_out = self.tokens_out

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "calls": calls,
                "last_seen_at": last_seen_at,
                "model": model,
                "provider": provider,
                "tokens_in": tokens_in,
                "tokens_out": tokens_out,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        calls = d.pop("calls")

        last_seen_at = isoparse(d.pop("last_seen_at"))

        model = d.pop("model")

        provider = d.pop("provider")

        tokens_in = d.pop("tokens_in")

        tokens_out = d.pop("tokens_out")

        unpriced_model = cls(
            calls=calls,
            last_seen_at=last_seen_at,
            model=model,
            provider=provider,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
        )

        unpriced_model.additional_properties = d
        return unpriced_model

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
