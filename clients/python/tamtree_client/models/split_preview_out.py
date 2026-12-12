from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.split_piece_out import SplitPieceOut


T = TypeVar("T", bound="SplitPreviewOut")


@_attrs_define
class SplitPreviewOut:
    """
    Attributes:
        overlap_pct (int):
        pieces (list['SplitPieceOut']):
        strategy (str):
        target_tokens (int):
        total_pieces (int):
        total_tokens (int):
        warnings (Union[Unset, list[str]]):
    """

    overlap_pct: int
    pieces: list["SplitPieceOut"]
    strategy: str
    target_tokens: int
    total_pieces: int
    total_tokens: int
    warnings: Union[Unset, list[str]] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        overlap_pct = self.overlap_pct

        pieces = []
        for pieces_item_data in self.pieces:
            pieces_item = pieces_item_data.to_dict()
            pieces.append(pieces_item)

        strategy = self.strategy

        target_tokens = self.target_tokens

        total_pieces = self.total_pieces

        total_tokens = self.total_tokens

        warnings: Union[Unset, list[str]] = UNSET
        if not isinstance(self.warnings, Unset):
            warnings = self.warnings

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "overlap_pct": overlap_pct,
                "pieces": pieces,
                "strategy": strategy,
                "target_tokens": target_tokens,
                "total_pieces": total_pieces,
                "total_tokens": total_tokens,
            }
        )
        if warnings is not UNSET:
            field_dict["warnings"] = warnings

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.split_piece_out import SplitPieceOut

        d = dict(src_dict)
        overlap_pct = d.pop("overlap_pct")

        pieces = []
        _pieces = d.pop("pieces")
        for pieces_item_data in _pieces:
            pieces_item = SplitPieceOut.from_dict(pieces_item_data)

            pieces.append(pieces_item)

        strategy = d.pop("strategy")

        target_tokens = d.pop("target_tokens")

        total_pieces = d.pop("total_pieces")

        total_tokens = d.pop("total_tokens")

        warnings = cast(list[str], d.pop("warnings", UNSET))

        split_preview_out = cls(
            overlap_pct=overlap_pct,
            pieces=pieces,
            strategy=strategy,
            target_tokens=target_tokens,
            total_pieces=total_pieces,
            total_tokens=total_tokens,
            warnings=warnings,
        )

        split_preview_out.additional_properties = d
        return split_preview_out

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
