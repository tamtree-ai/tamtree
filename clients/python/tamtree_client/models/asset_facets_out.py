from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.asset_facets_out_sources import AssetFacetsOutSources
    from ..models.facet_count import FacetCount


T = TypeVar("T", bound="AssetFacetsOut")


@_attrs_define
class AssetFacetsOut:
    """File counts per filter value, for the library's chips. Each dimension is
    counted under every other filter but not its own; `tags` is the top tags
    under all filters (they combine by AND).

        Attributes:
            kinds (list['FacetCount']):
            sources (AssetFacetsOutSources):
            tags (list['FacetCount']):
    """

    kinds: list["FacetCount"]
    sources: "AssetFacetsOutSources"
    tags: list["FacetCount"]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        kinds = []
        for kinds_item_data in self.kinds:
            kinds_item = kinds_item_data.to_dict()
            kinds.append(kinds_item)

        sources = self.sources.to_dict()

        tags = []
        for tags_item_data in self.tags:
            tags_item = tags_item_data.to_dict()
            tags.append(tags_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "kinds": kinds,
                "sources": sources,
                "tags": tags,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.asset_facets_out_sources import AssetFacetsOutSources
        from ..models.facet_count import FacetCount

        d = dict(src_dict)
        kinds = []
        _kinds = d.pop("kinds")
        for kinds_item_data in _kinds:
            kinds_item = FacetCount.from_dict(kinds_item_data)

            kinds.append(kinds_item)

        sources = AssetFacetsOutSources.from_dict(d.pop("sources"))

        tags = []
        _tags = d.pop("tags")
        for tags_item_data in _tags:
            tags_item = FacetCount.from_dict(tags_item_data)

            tags.append(tags_item)

        asset_facets_out = cls(
            kinds=kinds,
            sources=sources,
            tags=tags,
        )

        asset_facets_out.additional_properties = d
        return asset_facets_out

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
