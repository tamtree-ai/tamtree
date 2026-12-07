from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.rebuild_out import RebuildOut


T = TypeVar("T", bound="KbIndexOut")


@_attrs_define
class KbIndexOut:
    """Knowledge indexing 2.2/2.3: the index behind a vector-store KB.

    Attributes:
        generation (int):
        needs_rebuild (bool):
        pending_drops (Union[Unset, int]):  Default: 0.
        rebuild (Union['RebuildOut', None, Unset]):
    """

    generation: int
    needs_rebuild: bool
    pending_drops: Union[Unset, int] = 0
    rebuild: Union["RebuildOut", None, Unset] = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.rebuild_out import RebuildOut

        generation = self.generation

        needs_rebuild = self.needs_rebuild

        pending_drops = self.pending_drops

        rebuild: Union[None, Unset, dict[str, Any]]
        if isinstance(self.rebuild, Unset):
            rebuild = UNSET
        elif isinstance(self.rebuild, RebuildOut):
            rebuild = self.rebuild.to_dict()
        else:
            rebuild = self.rebuild

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "generation": generation,
                "needs_rebuild": needs_rebuild,
            }
        )
        if pending_drops is not UNSET:
            field_dict["pending_drops"] = pending_drops
        if rebuild is not UNSET:
            field_dict["rebuild"] = rebuild

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.rebuild_out import RebuildOut

        d = dict(src_dict)
        generation = d.pop("generation")

        needs_rebuild = d.pop("needs_rebuild")

        pending_drops = d.pop("pending_drops", UNSET)

        def _parse_rebuild(data: object) -> Union["RebuildOut", None, Unset]:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                rebuild_type_0 = RebuildOut.from_dict(data)

                return rebuild_type_0
            except:  # noqa: E722
                pass
            return cast(Union["RebuildOut", None, Unset], data)

        rebuild = _parse_rebuild(d.pop("rebuild", UNSET))

        kb_index_out = cls(
            generation=generation,
            needs_rebuild=needs_rebuild,
            pending_drops=pending_drops,
            rebuild=rebuild,
        )

        kb_index_out.additional_properties = d
        return kb_index_out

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
