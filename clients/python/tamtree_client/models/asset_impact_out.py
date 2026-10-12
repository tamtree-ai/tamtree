from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.asset_impact_out_load_by_name import AssetImpactOutLoadByName

if TYPE_CHECKING:
    from ..models.flow_ref import FlowRef


T = TypeVar("T", bound="AssetImpactOut")


@_attrs_define
class AssetImpactOut:
    """What deleting one asset touches. `run_ids` is capped (`run_count` is
    the true total); `flows` is a lower bound — only literal `Load Asset`
    references are found. `load_by_name`: `unchanged`, `repoints` (an older
    file of the same name takes over) or `missing`.

        Attributes:
            asset_id (str):
            flows (list['FlowRef']):
            load_by_name (AssetImpactOutLoadByName):
            name (str):
            run_count (int):
            run_ids (list[str]):
            size_bytes (int):
    """

    asset_id: str
    flows: list["FlowRef"]
    load_by_name: AssetImpactOutLoadByName
    name: str
    run_count: int
    run_ids: list[str]
    size_bytes: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        asset_id = self.asset_id

        flows = []
        for flows_item_data in self.flows:
            flows_item = flows_item_data.to_dict()
            flows.append(flows_item)

        load_by_name = self.load_by_name.value

        name = self.name

        run_count = self.run_count

        run_ids = self.run_ids

        size_bytes = self.size_bytes

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "asset_id": asset_id,
                "flows": flows,
                "load_by_name": load_by_name,
                "name": name,
                "run_count": run_count,
                "run_ids": run_ids,
                "size_bytes": size_bytes,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.flow_ref import FlowRef

        d = dict(src_dict)
        asset_id = d.pop("asset_id")

        flows = []
        _flows = d.pop("flows")
        for flows_item_data in _flows:
            flows_item = FlowRef.from_dict(flows_item_data)

            flows.append(flows_item)

        load_by_name = AssetImpactOutLoadByName(d.pop("load_by_name"))

        name = d.pop("name")

        run_count = d.pop("run_count")

        run_ids = cast(list[str], d.pop("run_ids"))

        size_bytes = d.pop("size_bytes")

        asset_impact_out = cls(
            asset_id=asset_id,
            flows=flows,
            load_by_name=load_by_name,
            name=name,
            run_count=run_count,
            run_ids=run_ids,
            size_bytes=size_bytes,
        )

        asset_impact_out.additional_properties = d
        return asset_impact_out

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
