import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, Union, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field
from dateutil.parser import isoparse

if TYPE_CHECKING:
    from ..models.widget_out_config import WidgetOutConfig


T = TypeVar("T", bound="WidgetOut")


@_attrs_define
class WidgetOut:
    """
    Attributes:
        allowed_origins (list[str]):
        config (WidgetOutConfig):
        created_at (datetime.datetime):
        flow_id (str):
        id (str):
        is_active (bool):
        name (str):
        rate_limit_rpm (Union[None, int]):
        updated_at (datetime.datetime):
        widget_type (str):
    """

    allowed_origins: list[str]
    config: "WidgetOutConfig"
    created_at: datetime.datetime
    flow_id: str
    id: str
    is_active: bool
    name: str
    rate_limit_rpm: Union[None, int]
    updated_at: datetime.datetime
    widget_type: str
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        allowed_origins = self.allowed_origins

        config = self.config.to_dict()

        created_at = self.created_at.isoformat()

        flow_id = self.flow_id

        id = self.id

        is_active = self.is_active

        name = self.name

        rate_limit_rpm: Union[None, int]
        rate_limit_rpm = self.rate_limit_rpm

        updated_at = self.updated_at.isoformat()

        widget_type = self.widget_type

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "allowed_origins": allowed_origins,
                "config": config,
                "created_at": created_at,
                "flow_id": flow_id,
                "id": id,
                "is_active": is_active,
                "name": name,
                "rate_limit_rpm": rate_limit_rpm,
                "updated_at": updated_at,
                "widget_type": widget_type,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.widget_out_config import WidgetOutConfig

        d = dict(src_dict)
        allowed_origins = cast(list[str], d.pop("allowed_origins"))

        config = WidgetOutConfig.from_dict(d.pop("config"))

        created_at = isoparse(d.pop("created_at"))

        flow_id = d.pop("flow_id")

        id = d.pop("id")

        is_active = d.pop("is_active")

        name = d.pop("name")

        def _parse_rate_limit_rpm(data: object) -> Union[None, int]:
            if data is None:
                return data
            return cast(Union[None, int], data)

        rate_limit_rpm = _parse_rate_limit_rpm(d.pop("rate_limit_rpm"))

        updated_at = isoparse(d.pop("updated_at"))

        widget_type = d.pop("widget_type")

        widget_out = cls(
            allowed_origins=allowed_origins,
            config=config,
            created_at=created_at,
            flow_id=flow_id,
            id=id,
            is_active=is_active,
            name=name,
            rate_limit_rpm=rate_limit_rpm,
            updated_at=updated_at,
            widget_type=widget_type,
        )

        widget_out.additional_properties = d
        return widget_out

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
