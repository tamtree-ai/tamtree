import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

if TYPE_CHECKING:
    from ..models.asset_out import AssetOut


T = TypeVar("T", bound="AssetGroupOut")


@_attrs_define
class AssetGroupOut:
    """One output in the library — every asset a run saved, or one upload.
    `key` is the run id, else the lone asset's id; `cover` is the asset that
    pictures the output (an image, else a video), if any.

        Attributes:
            cover (Union['AssetOut', None]):
            created_at (datetime.datetime):
            flow_id (Union[None, str]):
            flow_name (Union[None, str]):
            items (list['AssetOut']):
            key (str):
            run_id (Union[None, str]):
            size_bytes (int):
            title (str):
    """

    cover: Union["AssetOut", None]
    created_at: datetime.datetime
    flow_id: Union[None, str]
    flow_name: Union[None, str]
    items: list["AssetOut"]
    key: str
    run_id: Union[None, str]
    size_bytes: int
    title: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.asset_out import AssetOut

        cover: Union[None, dict[str, Any]]
        if isinstance(self.cover, AssetOut):
            cover = self.cover.to_dict()
        else:
            cover = self.cover

        created_at = self.created_at.isoformat()

        flow_id: Union[None, str]
        flow_id = self.flow_id

        flow_name: Union[None, str]
        flow_name = self.flow_name

        items = []
        for items_item_data in self.items:
            items_item = items_item_data.to_dict()
            items.append(items_item)

        key = self.key

        run_id: Union[None, str]
        run_id = self.run_id

        size_bytes = self.size_bytes

        title = self.title

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "cover": cover,
                "created_at": created_at,
                "flow_id": flow_id,
                "flow_name": flow_name,
                "items": items,
                "key": key,
                "run_id": run_id,
                "size_bytes": size_bytes,
                "title": title,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.asset_out import AssetOut

        d = dict(src_dict)

        def _parse_cover(data: object) -> Union["AssetOut", None]:
            if data is None:
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                cover_type_0 = AssetOut.from_dict(data)

                return cover_type_0
            except:  # noqa: E722
                pass
            return cast(Union["AssetOut", None], data)

        cover = _parse_cover(d.pop("cover"))

        created_at = isoparse(d.pop("created_at"))

        def _parse_flow_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        flow_id = _parse_flow_id(d.pop("flow_id"))

        def _parse_flow_name(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        flow_name = _parse_flow_name(d.pop("flow_name"))

        items = []
        _items = d.pop("items")
        for items_item_data in _items:
            items_item = AssetOut.from_dict(items_item_data)

            items.append(items_item)

        key = d.pop("key")

        def _parse_run_id(data: object) -> Union[None, str]:
            if data is None:
                return data
            return cast(Union[None, str], data)

        run_id = _parse_run_id(d.pop("run_id"))

        size_bytes = d.pop("size_bytes")

        title = d.pop("title")

        asset_group_out = cls(
            cover=cover,
            created_at=created_at,
            flow_id=flow_id,
            flow_name=flow_name,
            items=items,
            key=key,
            run_id=run_id,
            size_bytes=size_bytes,
            title=title,
        )

        asset_group_out.additional_properties = d
        return asset_group_out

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
