from collections.abc import Mapping
from typing import Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="RebuildPreflightOut")


@_attrs_define
class RebuildPreflightOut:
    """What a rebuild will do, for the dialog that asks before starting one.

    Attributes:
        cannot_rebuild (int):
        cost_usd (Union[None, float]):
        documents (int):
        moving (bool):
        supported (bool):
        tokens (int):
        detail (Union[Unset, str]):  Default: ''.
    """

    cannot_rebuild: int
    cost_usd: Union[None, float]
    documents: int
    moving: bool
    supported: bool
    tokens: int
    detail: Union[Unset, str] = ""
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        cannot_rebuild = self.cannot_rebuild

        cost_usd: Union[None, float]
        cost_usd = self.cost_usd

        documents = self.documents

        moving = self.moving

        supported = self.supported

        tokens = self.tokens

        detail = self.detail

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "cannot_rebuild": cannot_rebuild,
                "cost_usd": cost_usd,
                "documents": documents,
                "moving": moving,
                "supported": supported,
                "tokens": tokens,
            }
        )
        if detail is not UNSET:
            field_dict["detail"] = detail

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        cannot_rebuild = d.pop("cannot_rebuild")

        def _parse_cost_usd(data: object) -> Union[None, float]:
            if data is None:
                return data
            return cast(Union[None, float], data)

        cost_usd = _parse_cost_usd(d.pop("cost_usd"))

        documents = d.pop("documents")

        moving = d.pop("moving")

        supported = d.pop("supported")

        tokens = d.pop("tokens")

        detail = d.pop("detail", UNSET)

        rebuild_preflight_out = cls(
            cannot_rebuild=cannot_rebuild,
            cost_usd=cost_usd,
            documents=documents,
            moving=moving,
            supported=supported,
            tokens=tokens,
            detail=detail,
        )

        rebuild_preflight_out.additional_properties = d
        return rebuild_preflight_out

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
